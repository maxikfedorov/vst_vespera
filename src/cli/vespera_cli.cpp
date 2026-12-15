// VESPERA offline CLI: registry dump, WAV processing and 1B invariant probes.
#include "parameter_registry.h"
#include "vespera_engine.h"
#include "wav_io.h"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <limits>
#include <new>
#include <string>
#include <vector>

using namespace vespera;

// ---------------------------------------------------------------------------
// Global allocation counter for --rt-alloc-test.
// ---------------------------------------------------------------------------
static std::atomic<long long> gAllocCount{0};
static std::atomic<bool> gCountAllocs{false};

void* operator new(std::size_t size)
{
    if (gCountAllocs.load(std::memory_order_relaxed))
        gAllocCount.fetch_add(1, std::memory_order_relaxed);
    void* p = std::malloc(size == 0 ? 1 : size);
    if (p == nullptr)
        throw std::bad_alloc();
    return p;
}
void* operator new[](std::size_t size)
{
    return ::operator new(size);
}
void operator delete(void* p) noexcept
{
    std::free(p);
}
void operator delete[](void* p) noexcept
{
    std::free(p);
}
void operator delete(void* p, std::size_t) noexcept
{
    std::free(p);
}
void operator delete[](void* p, std::size_t) noexcept
{
    std::free(p);
}

namespace
{
std::string escapeJson(const std::string& s)
{
    std::string out;
    for (unsigned char c : s)
    {
        if (c == '"' || c == '\\')
            out.push_back('\\');
        if (c == '\n')
        {
            out += "\\n";
            continue;
        }
        out.push_back(static_cast<char>(c));
    }
    return out;
}

struct Json
{
    std::string text = "{";
    bool first = true;
    void key(const std::string& k)
    {
        if (! first)
            text += ",";
        first = false;
        text += "\"" + escapeJson(k) + "\":";
    }
    void value(double v)
    {
        if (! std::isfinite(v))
        {
            text += "null";
            return;
        }
        char buf[96];
        std::snprintf(buf, sizeof(buf), "%.9g", v);
        text += buf;
    }
    void value(long long v) { text += std::to_string(v); }
    void value(bool v) { text += v ? "true" : "false"; }
    void value(const std::string& v) { text += "\"" + escapeJson(v) + "\""; }
    void raw(const std::string& v) { text += v; }
    void rawObjectBegin()
    {
        text += "{";
        first = true;
    }
    void beginObject(const std::string& k)
    {
        key(k);
        text += "{";
        first = true;
    }
    void endObject()
    {
        text += "}";
        first = false;
    }
    void beginArray(const std::string& k)
    {
        key(k);
        text += "[";
        first = true;
    }
    void endArray()
    {
        text += "]";
        first = false;
    }
    void separator()
    {
        if (! first)
            text += ",";
        first = false;
    }
    std::string finish()
    {
        text += "}";
        return text;
    }
};

struct Args
{
    std::string mode;
    std::string in;
    std::string out;
    std::string json;
    int block = 512;
    std::vector<std::pair<int, float>> params;
};

bool loadInput(const std::string& path, AudioBuffer& buffer, std::string& error)
{
    if (path.empty())
    {
        error = "--in is required";
        return false;
    }
    return readWav(path, buffer, error);
}

void applyParams(ParameterSnapshot& snapshot, const Args& args)
{
    for (const auto& p : args.params)
        snapshot.values[static_cast<std::size_t>(p.first)] = p.second;
}

double peakDbfs(const std::vector<float>& samples)
{
    float peak = 0.0f;
    for (float s : samples)
        peak = std::max(peak, std::fabs(s));
    return peak > 0.0f ? 20.0 * std::log10(static_cast<double>(peak)) : -1000.0;
}

double maxAbs(const std::vector<float>& samples)
{
    float peak = 0.0f;
    for (float s : samples)
        peak = std::max(peak, std::fabs(s));
    return static_cast<double>(peak);
}

void processInterleaved(VesperaEngine& engine, const ParameterSnapshot& snapshot, const AudioBuffer& input,
                        AudioBuffer& output, int blockSize)
{
    output.sampleRate = input.sampleRate;
    output.channels = input.channels;
    const int frames = input.frames();
    const int channels = input.channels;
    output.interleaved.assign(static_cast<std::size_t>(frames) * static_cast<std::size_t>(channels), 0.0f);

    std::vector<float> inScratch[2];
    std::vector<float> outScratch[2];
    for (int c = 0; c < std::min(channels, 2); ++c)
    {
        inScratch[c].resize(static_cast<std::size_t>(blockSize));
        outScratch[c].resize(static_cast<std::size_t>(blockSize));
    }

    for (int offset = 0; offset < frames; offset += blockSize)
    {
        const int n = std::min(blockSize, frames - offset);
        for (int c = 0; c < std::min(channels, 2); ++c)
            for (int i = 0; i < n; ++i)
                inScratch[c][static_cast<std::size_t>(i)] =
                    input.interleaved[static_cast<std::size_t>(offset + i) * static_cast<std::size_t>(channels) +
                                      static_cast<std::size_t>(c)];
        const float* inPtrs[2] = {inScratch[0].data(), channels > 1 ? inScratch[1].data() : nullptr};
        float* outPtrs[2] = {outScratch[0].data(), channels > 1 ? outScratch[1].data() : nullptr};
        engine.process(inPtrs, outPtrs, std::min(channels, 2), n, snapshot);
        for (int c = 0; c < std::min(channels, 2); ++c)
            for (int i = 0; i < n; ++i)
                output.interleaved[static_cast<std::size_t>(offset + i) * static_cast<std::size_t>(channels) +
                                   static_cast<std::size_t>(c)] = outScratch[c][static_cast<std::size_t>(i)];
        // More than 2 input channels: copy remaining channels untouched.
        for (int c = 2; c < channels; ++c)
            for (int i = 0; i < n; ++i)
                output.interleaved[static_cast<std::size_t>(offset + i) * static_cast<std::size_t>(channels) +
                                   static_cast<std::size_t>(c)] =
                    input.interleaved[static_cast<std::size_t>(offset + i) * static_cast<std::size_t>(channels) +
                                      static_cast<std::size_t>(c)];
    }
}

int runDump()
{
    // Rebuild cleanly with manual JSON to avoid placeholder quirks.
    std::string out = "{\"mode\":\"dump-params\",\"count\":" + std::to_string(kParamCount) + ",\"params\":[";
    for (std::size_t i = 0; i < kParamSpecs.size(); ++i)
    {
        const auto& spec = kParamSpecs[i];
        if (i > 0)
            out += ",";
        out += "{\"id\":\"" + escapeJson(spec.id) + "\",";
        out += "\"display_name\":\"" + escapeJson(spec.displayName) + "\",";
        out += "\"type\":\"" + std::string(paramTypeName(spec.type)) + "\",";
        out += "\"range\":\"" + escapeJson(spec.rangeText) + "\",";
        out += "\"default\":\"" + escapeJson(spec.defaultText) + "\",";
        out += "\"default_text\":\"" + escapeJson(spec.defaultText) + "\",";
        out += "\"skew\":\"" + escapeJson(spec.skewText) + "\",";
        char buf[128];
        std::snprintf(buf, sizeof(buf), "\"min\":%.9g,\"max\":%.9g,\"default_value\":%.9g,",
                      static_cast<double>(spec.minValue), static_cast<double>(spec.maxValue),
                      static_cast<double>(spec.defaultValue));
        out += buf;
        out += std::string("\"log\":") + (spec.logarithmic ? "true" : "false") + ",\"choices\":[";
        if (spec.choiceLabels != nullptr)
        {
            const std::string labels(spec.choiceLabels);
            std::size_t pos = 0;
            bool first = true;
            while (pos <= labels.size())
            {
                const std::size_t bar = labels.find('|', pos);
                const std::string token =
                    labels.substr(pos, bar == std::string::npos ? std::string::npos : bar - pos);
                if (! first)
                    out += ",";
                first = false;
                out += "\"" + escapeJson(token) + "\"";
                if (bar == std::string::npos)
                    break;
                pos = bar + 1;
            }
        }
        out += "]}";
    }
    out += "]}";
    std::cout << out << std::endl;
    return 0;
}

int runProcess(const Args& args)
{
    AudioBuffer input;
    std::string error;
    if (! loadInput(args.in, input, error))
    {
        std::cerr << error << std::endl;
        return 2;
    }
    if (args.out.empty())
    {
        std::cerr << "--out is required" << std::endl;
        return 2;
    }
    auto snapshot = makeDefaultSnapshot();
    applyParams(snapshot, args);

    VesperaEngine engine;
    engine.prepare(static_cast<double>(input.sampleRate), args.block, input.channels);
    AudioBuffer output;
    processInterleaved(engine, snapshot, input, output, args.block);
    if (! writeWavFloat32(args.out, output, error))
    {
        std::cerr << error << std::endl;
        return 2;
    }
    const auto diag = engine.diagnostics();
    Json j;
    j.key("mode");
    j.value(std::string("process"));
    j.key("frames");
    j.value(static_cast<long long>(output.frames()));
    j.key("sample_rate");
    j.value(static_cast<long long>(output.sampleRate));
    j.key("channels");
    j.value(static_cast<long long>(output.channels));
    j.key("peak_db");
    j.value(peakDbfs(output.interleaved));
    j.key("non_finite");
    j.value(static_cast<long long>(diag.nonFiniteCount));
    std::cout << j.finish() << std::endl;
    return 0;
}

int runNullTest(const Args& args)
{
    AudioBuffer input;
    std::string error;
    if (! loadInput(args.in, input, error))
    {
        std::cerr << error << std::endl;
        return 2;
    }
    auto snapshot = makeDefaultSnapshot();
    applyParams(snapshot, args);
    // Hard-bypass contract: force both poles OFF.
    snapshot[Param::CORE_CHAMBER_ON] = 0.0f;
    snapshot[Param::CORE_AETHER_ON] = 0.0f;

    VesperaEngine engine;
    engine.prepare(static_cast<double>(input.sampleRate), args.block, input.channels);
    AudioBuffer output;
    processInterleaved(engine, snapshot, input, output, args.block);

    double maxDiff = 0.0;
    double maxDiffCh[2] = {0.0, 0.0};
    const int chCount = std::min(input.channels, 2);
    for (int f = 0; f < input.frames(); ++f)
    {
        for (int c = 0; c < input.channels; ++c)
        {
            const std::size_t idx = static_cast<std::size_t>(f) * static_cast<std::size_t>(input.channels) +
                                    static_cast<std::size_t>(c);
            const double d = std::fabs(static_cast<double>(input.interleaved[idx]) - output.interleaved[idx]);
            maxDiff = std::max(maxDiff, d);
            if (c < 2)
                maxDiffCh[c] = std::max(maxDiffCh[c], d);
        }
    }
    const bool stereoIsolation = chCount >= 2 ? (maxDiffCh[0] == 0.0 && maxDiffCh[1] == 0.0) : true;
    const bool pass = maxDiff == 0.0 && stereoIsolation && engine.diagnostics().nonFiniteCount == 0;
    Json j;
    j.key("mode");
    j.value(std::string("null-test"));
    j.key("frames");
    j.value(static_cast<long long>(input.frames()));
    j.key("channels");
    j.value(static_cast<long long>(input.channels));
    j.key("sample_rate");
    j.value(static_cast<long long>(input.sampleRate));
    j.key("max_abs_diff");
    j.value(maxDiff);
    j.key("max_abs_diff_l");
    j.value(maxDiffCh[0]);
    j.key("max_abs_diff_r");
    j.value(maxDiffCh[1]);
    j.key("stereo_isolation");
    j.value(stereoIsolation);
    j.key("non_finite");
    j.value(static_cast<long long>(engine.diagnostics().nonFiniteCount));
    j.key("pass");
    j.value(pass);
    std::cout << j.finish() << std::endl;
    return pass ? 0 : 1;
}

int runSilenceTest(const Args& args)
{
    constexpr int sampleRate = 48000;
    const int block = std::max(1, args.block);
    const int blocksPerPass = 8;
    const int frames = block * blocksPerPass;
    const int channels = 2;
    std::vector<float> zero(static_cast<std::size_t>(block) * static_cast<std::size_t>(channels), 0.0f);
    std::vector<float> out(static_cast<std::size_t>(block) * static_cast<std::size_t>(channels), 0.0f);

    VesperaEngine engine;
    engine.prepare(sampleRate, block, channels);
    auto snapshot = makeDefaultSnapshot();
    snapshot[Param::CORE_CHAMBER_ON] = 1.0f;
    snapshot[Param::CORE_AETHER_ON] = 1.0f;
    snapshot[Param::SYS_MIX] = 100.0f;

    double worstPeak = 0.0;
    double maxAbsDc = 0.0;
    auto runPass = [&]() {
        for (int b = 0; b < blocksPerPass; ++b)
        {
            const float* inPtrs[2] = {zero.data(), zero.data() + block};
            float* outPtrs[2] = {out.data(), out.data() + block};
            engine.process(inPtrs, outPtrs, channels, block, snapshot);
            for (float s : out)
            {
                worstPeak = std::max(worstPeak, static_cast<double>(std::fabs(s)));
            }
            double sum = 0.0;
            for (float s : out)
                sum += static_cast<double>(s);
            maxAbsDc = std::max(maxAbsDc, std::fabs(sum / static_cast<double>(out.size())));
        }
    };
    (void) frames;

    for (std::size_t i = 0; i < kParamSpecs.size(); ++i)
    {
        const auto& spec = kParamSpecs[i];
        snapshot.values[i] = spec.minValue;
        runPass();
        snapshot.values[i] = spec.maxValue;
        runPass();
        snapshot.values[i] = spec.defaultValue;
    }
    const double worstPeakDb = worstPeak > 0.0 ? 20.0 * std::log10(worstPeak) : -1000.0;
    const auto diag = engine.diagnostics();
    const bool pass = worstPeakDb < -120.0 && maxAbsDc == 0.0 && diag.nonFiniteCount == 0;
    Json j;
    j.key("mode");
    j.value(std::string("silence-test"));
    j.key("worst_peak_db");
    j.value(worstPeakDb);
    j.key("max_abs_dc");
    j.value(maxAbsDc);
    j.key("dc_offset");
    j.value(maxAbsDc);
    j.key("peak_db");
    j.value(worstPeakDb);
    j.key("non_finite");
    j.value(static_cast<long long>(diag.nonFiniteCount));
    j.key("pass");
    j.value(pass);
    std::cout << j.finish() << std::endl;
    return pass ? 0 : 1;
}

int runRtAllocTest(const Args& args)
{
    const int block = std::max(1, args.block);
    const int blocks = 64;
    auto snapshot = makeDefaultSnapshot();
    snapshot[Param::CORE_CHAMBER_ON] = 1.0f;
    snapshot[Param::CORE_AETHER_ON] = 1.0f;
    snapshot[Param::SYS_MIX] = 100.0f;

    std::vector<float> inL(static_cast<std::size_t>(block), 0.25f);
    std::vector<float> inR(static_cast<std::size_t>(block), -0.25f);
    std::vector<float> outL(static_cast<std::size_t>(block), 0.0f);
    std::vector<float> outR(static_cast<std::size_t>(block), 0.0f);
    const float* inPtrs[2] = {inL.data(), inR.data()};
    float* outPtrs[2] = {outL.data(), outR.data()};

    VesperaEngine engine;
    engine.prepare(48000.0, block, 2);
    // Warm up before arming the counter (state is preallocated in prepare()).
    engine.process(inPtrs, outPtrs, 2, block, snapshot);

    gAllocCount.store(0, std::memory_order_relaxed);
    gCountAllocs.store(true, std::memory_order_relaxed);
    for (int b = 0; b < blocks; ++b)
        engine.process(inPtrs, outPtrs, 2, block, snapshot);
    gCountAllocs.store(false, std::memory_order_relaxed);
    const long long allocations = gAllocCount.load(std::memory_order_relaxed);
    const auto diag = engine.diagnostics();
    const bool pass = allocations == 0 && diag.nonFiniteCount == 0;
    Json j;
    j.key("mode");
    j.value(std::string("rt-alloc-test"));
    j.key("allocations");
    j.value(allocations);
    j.key("blocks");
    j.value(static_cast<long long>(blocks));
    j.key("samples");
    j.value(static_cast<long long>(blocks * block));
    j.key("non_finite");
    j.value(static_cast<long long>(diag.nonFiniteCount));
    j.key("pass");
    j.value(pass);
    std::cout << j.finish() << std::endl;
    return pass ? 0 : 1;
}

int runMultiSrTest(const Args& args)
{
    (void) args;
    const int rates[] = {44100, 48000, 88200, 96000, 192000};
    const int blocks[] = {16, 64, 512, 2048, 4096};
    auto snapshot = makeDefaultSnapshot();
    snapshot[Param::CORE_CHAMBER_ON] = 1.0f;
    snapshot[Param::CORE_AETHER_ON] = 1.0f;
    snapshot[Param::SYS_MIX] = 100.0f;

    int total = 0;
    int passed = 0;
    bool allFinite = true;
    for (int sr : rates)
    {
        for (int block : blocks)
        {
            ++total;
            std::vector<float> inL(static_cast<std::size_t>(block));
            std::vector<float> inR(static_cast<std::size_t>(block));
            std::vector<float> outL(static_cast<std::size_t>(block));
            std::vector<float> outR(static_cast<std::size_t>(block));
            VesperaEngine engine;
            engine.prepare(static_cast<double>(sr), block, 2);
            const int nBlocks = std::max(4, static_cast<int>(0.12 * sr) / block);
            bool comboFinite = true;
            double comboPeak = 0.0;
            for (int b = 0; b < nBlocks; ++b)
            {
                for (int i = 0; i < block; ++i)
                {
                    const double t = static_cast<double>(b * block + i) / sr;
                    inL[static_cast<std::size_t>(i)] = static_cast<float>(0.20 * std::sin(2.0 * 3.14159265358979323846 * 220.0 * t));
                    inR[static_cast<std::size_t>(i)] = static_cast<float>(0.20 * std::sin(2.0 * 3.14159265358979323846 * 330.0 * t));
                }
                const float* inPtrs[2] = {inL.data(), inR.data()};
                float* outPtrs[2] = {outL.data(), outR.data()};
                engine.process(inPtrs, outPtrs, 2, block, snapshot);
                for (int i = 0; i < block; ++i)
                {
                    if (! std::isfinite(outL[static_cast<std::size_t>(i)]) ||
                        ! std::isfinite(outR[static_cast<std::size_t>(i)]))
                        comboFinite = false;
                    comboPeak = std::max(comboPeak, std::fabs(static_cast<double>(outL[static_cast<std::size_t>(i)])));
                    comboPeak = std::max(comboPeak, std::fabs(static_cast<double>(outR[static_cast<std::size_t>(i)])));
                }
            }
            const bool ok = comboFinite && comboPeak > 0.01 && engine.diagnostics().nonFiniteCount == 0;
            allFinite = allFinite && comboFinite;
            if (ok)
                ++passed;
        }
    }

    auto benchRtf = [&](int sr) {
        const int block = 512;
        VesperaEngine engine;
        engine.prepare(static_cast<double>(sr), block, 2);
        std::vector<float> inL(static_cast<std::size_t>(block));
        std::vector<float> inR(static_cast<std::size_t>(block));
        std::vector<float> outL(static_cast<std::size_t>(block));
        std::vector<float> outR(static_cast<std::size_t>(block));
        for (int i = 0; i < block; ++i)
        {
            const double t = static_cast<double>(i) / sr;
            inL[static_cast<std::size_t>(i)] = static_cast<float>(0.2 * std::sin(2.0 * 3.14159265358979323846 * 220.0 * t));
            inR[static_cast<std::size_t>(i)] = static_cast<float>(0.2 * std::sin(2.0 * 3.14159265358979323846 * 330.0 * t));
        }
        const int totalSamples = sr * 2; // 2 seconds of audio
        const int nBlocks = totalSamples / block;
        const float* inPtrs[2] = {inL.data(), inR.data()};
        float* outPtrs[2] = {outL.data(), outR.data()};
        const auto t0 = std::chrono::steady_clock::now();
        for (int b = 0; b < nBlocks; ++b)
            engine.process(inPtrs, outPtrs, 2, block, snapshot);
        const auto t1 = std::chrono::steady_clock::now();
        const double elapsed = std::chrono::duration<double>(t1 - t0).count();
        const double audioSeconds = static_cast<double>(nBlocks * block) / sr;
        return elapsed / audioSeconds;
    };
    const double rtf48 = benchRtf(48000);
    const double rtf96 = benchRtf(96000);
    const bool rtf48ok = rtf48 < 0.015;
    const bool rtf96ok = rtf96 < 0.030;
    const bool pass = total == 25 && passed == 25 && allFinite && rtf48ok && rtf96ok;
    Json j;
    j.key("mode");
    j.value(std::string("multi-sr-test"));
    j.key("combinations_total");
    j.value(static_cast<long long>(total));
    j.key("combinations_passed");
    j.value(static_cast<long long>(passed));
    j.key("total");
    j.value(static_cast<long long>(total));
    j.key("passed");
    j.value(static_cast<long long>(passed));
    j.key("all_finite");
    j.value(allFinite);
    j.key("rtf_48k");
    j.value(rtf48);
    j.key("rtf_96k");
    j.value(rtf96);
    j.key("rtf_48k_ok");
    j.value(rtf48ok);
    j.key("rtf_96k_ok");
    j.value(rtf96ok);
    j.key("pass");
    j.value(pass);
    std::cout << j.finish() << std::endl;
    return pass ? 0 : 1;
}

int runHibernationTest(const Args& args)
{
    const int sr = 48000;
    const int block = 512;
    auto snapshot = makeDefaultSnapshot();
    snapshot[Param::CORE_CHAMBER_ON] = 1.0f;
    snapshot[Param::CORE_AETHER_ON] = 1.0f;
    snapshot[Param::SYS_MIX] = 100.0f;

    std::vector<float> sigL(static_cast<std::size_t>(block));
    std::vector<float> sigR(static_cast<std::size_t>(block));
    std::vector<float> zeroL(static_cast<std::size_t>(block), 0.0f);
    std::vector<float> zeroR(static_cast<std::size_t>(block), 0.0f);
    std::vector<float> denL(static_cast<std::size_t>(block), 1.0e-39f);
    std::vector<float> denR(static_cast<std::size_t>(block), -1.0e-39f);
    std::vector<float> outL(static_cast<std::size_t>(block), 0.0f);
    std::vector<float> outR(static_cast<std::size_t>(block), 0.0f);
    for (int i = 0; i < block; ++i)
    {
        const double t = static_cast<double>(i) / sr;
        sigL[static_cast<std::size_t>(i)] = static_cast<float>(0.2 * std::sin(2.0 * 3.14159265358979323846 * 220.0 * t));
        sigR[static_cast<std::size_t>(i)] = static_cast<float>(0.2 * std::sin(2.0 * 3.14159265358979323846 * 330.0 * t));
    }
    const float* sigPtrs[2] = {sigL.data(), sigR.data()};
    const float* zeroPtrs[2] = {zeroL.data(), zeroR.data()};
    const float* denPtrs[2] = {denL.data(), denR.data()};
    float* outPtrs[2] = {outL.data(), outR.data()};

    VesperaEngine engine;
    engine.prepare(static_cast<double>(sr), block, 2);
    // Warm up active path (leave bypass, complete 8 ms fade-in).
    for (int i = 0; i < 16; ++i)
        engine.process(sigPtrs, outPtrs, 2, block, snapshot);

    const int activeBlocks = 150; // 1.6 s < 2.0 s hibernation threshold
    const auto tA0 = std::chrono::steady_clock::now();
    for (int i = 0; i < activeBlocks; ++i)
        engine.process(zeroPtrs, outPtrs, 2, block, snapshot);
    const auto tA1 = std::chrono::steady_clock::now();
    const double activeSeconds = std::chrono::duration<double>(tA1 - tA0).count();

    // Cross 2.0 s silence threshold and enter hibernation.
    for (int i = 0; i < 60; ++i)
        engine.process(zeroPtrs, outPtrs, 2, block, snapshot);
    const auto diagSleep = engine.diagnostics();
    const bool slept = diagSleep.sleeping && diagSleep.sleepTransitions >= 1;

    // Measure sleeping throughput (200 trials x 150 blocks).
    const int trials = 200;
    const auto tS0 = std::chrono::steady_clock::now();
    for (int tr = 0; tr < trials; ++tr)
        for (int i = 0; i < activeBlocks; ++i)
            engine.process(zeroPtrs, outPtrs, 2, block, snapshot);
    const auto tS1 = std::chrono::steady_clock::now();
    const double sleepTotalSeconds = std::chrono::duration<double>(tS1 - tS0).count();
    const double sleepSeconds = sleepTotalSeconds / static_cast<double>(trials);
    const double speedup = sleepSeconds > 0.0 ? activeSeconds / sleepSeconds : 0.0;

    // Wake in 0 samples: first sample of the block must already be processed.
    sigL[0] = 0.25f;
    sigR[0] = -0.25f;
    engine.process(sigPtrs, outPtrs, 2, block, snapshot);
    const auto diagWake = engine.diagnostics();
    const bool woke = ! diagWake.sleeping && diagWake.wakeTransitions >= 1;
    const bool zeroSampleWake = woke && outL[0] != 0.0f && std::isfinite(outL[0]) &&
                                std::isfinite(outR[0]);
    sigL[0] = 0.0f;
    sigR[0] = 0.0f;

    // Denormal tail CPU ratio: active path on zero vs subnormal/denormal input
    // (< 1e-6, FTZ+DAZ active), before 2 s silence threshold.
    const int denBlocks = 48; // ~0.5 s
    std::vector<double> ratios;
    for (int trial = 0; trial < 7; ++trial)
    {
        // Reset silence accounting with a non-silent block.
        engine.process(sigPtrs, outPtrs, 2, block, snapshot);
        auto t0 = std::chrono::steady_clock::now();
        for (int i = 0; i < denBlocks; ++i)
            engine.process(zeroPtrs, outPtrs, 2, block, snapshot);
        auto t1 = std::chrono::steady_clock::now();
        engine.process(sigPtrs, outPtrs, 2, block, snapshot);
        auto t2 = std::chrono::steady_clock::now();
        for (int i = 0; i < denBlocks; ++i)
            engine.process(denPtrs, outPtrs, 2, block, snapshot);
        auto t3 = std::chrono::steady_clock::now();
        const double tZero = std::chrono::duration<double>(t1 - t0).count();
        const double tDen = std::chrono::duration<double>(t3 - t2).count();
        if (tZero > 0.0)
            ratios.push_back(tDen / tZero);
    }
    std::sort(ratios.begin(), ratios.end());
    const double denormalRatio = ratios.empty() ? 99.0 : ratios[ratios.size() / 2];
    const bool denormalOk = denormalRatio < 1.05;
    const bool pass = slept && woke && zeroSampleWake && speedup >= 3.0 && denormalOk &&
                      engine.diagnostics().nonFiniteCount == 0;
    Json j;
    j.key("mode");
    j.value(std::string("hibernation-test"));
    j.key("sleeping");
    j.value(diagSleep.sleeping);
    j.key("sleep_transitions");
    j.value(static_cast<long long>(diagSleep.sleepTransitions));
    j.key("wake_transitions");
    j.value(static_cast<long long>(diagWake.wakeTransitions));
    j.key("active_seconds");
    j.value(activeSeconds);
    j.key("sleep_seconds_per_run");
    j.value(sleepSeconds);
    j.key("speedup");
    j.value(speedup);
    j.key("woke");
    j.value(woke);
    j.key("zero_sample_wake");
    j.value(zeroSampleWake);
    j.key("denormal_tail_cpu_ratio");
    j.value(denormalRatio);
    j.key("denormal_tail_ok");
    j.value(denormalOk);
    j.key("non_finite");
    j.value(static_cast<long long>(engine.diagnostics().nonFiniteCount));
    j.key("pass");
    j.value(pass);
    std::cout << j.finish() << std::endl;
    return pass ? 0 : 1;
}

int runLimiterTest(const Args& args)
{
    const int sr = 48000;
    const int block = std::max(1, args.block);
    const int totalFrames = sr; // 1 s
    std::vector<float> inL(static_cast<std::size_t>(block));
    std::vector<float> inR(static_cast<std::size_t>(block));
    std::vector<float> outL(static_cast<std::size_t>(block));
    std::vector<float> outR(static_cast<std::size_t>(block));
    auto snapshot = makeDefaultSnapshot();
    snapshot[Param::CORE_CHAMBER_ON] = 1.0f;
    snapshot[Param::CORE_AETHER_ON] = 1.0f;
    snapshot[Param::SYS_MIX] = 100.0f;
    snapshot[Param::ADV_INPUT_TRIM] = 0.0f;
    snapshot[Param::SYS_OUTPUT] = 0.0f;

    const double amp = std::pow(10.0, 12.0 / 20.0); // +12 dBFS
    VesperaEngine engine;
    engine.prepare(static_cast<double>(sr), block, 2);
    double peak = 0.0;
    bool allFinite = true;
    for (int offset = 0; offset < totalFrames; offset += block)
    {
        const int n = std::min(block, totalFrames - offset);
        for (int i = 0; i < n; ++i)
        {
            const double t = static_cast<double>(offset + i) / sr;
            const float v = static_cast<float>(amp * std::sin(2.0 * 3.14159265358979323846 * 1000.0 * t));
            inL[static_cast<std::size_t>(i)] = v;
            inR[static_cast<std::size_t>(i)] = v;
        }
        const float* inPtrs[2] = {inL.data(), inR.data()};
        float* outPtrs[2] = {outL.data(), outR.data()};
        engine.process(inPtrs, outPtrs, 2, n, snapshot);
        for (int i = 0; i < n; ++i)
        {
            if (! std::isfinite(outL[static_cast<std::size_t>(i)]) ||
                ! std::isfinite(outR[static_cast<std::size_t>(i)]))
                allFinite = false;
            peak = std::max(peak, static_cast<double>(std::fabs(outL[static_cast<std::size_t>(i)])));
            peak = std::max(peak, static_cast<double>(std::fabs(outR[static_cast<std::size_t>(i)])));
        }
    }
    const double peakDb = peak > 0.0 ? 20.0 * std::log10(peak) : -1000.0;
    const auto diag = engine.diagnostics();
    const bool pass = allFinite && diag.nonFiniteCount == 0 && peakDb <= -0.09;
    Json j;
    j.key("mode");
    j.value(std::string("limiter-test"));
    j.key("input_peak_dbfs");
    j.value(12.0);
    j.key("output_peak_dbfs");
    j.value(peakDb);
    j.key("output_peak_db");
    j.value(peakDb);
    j.key("peak_db");
    j.value(peakDb);
    j.key("ceiling_dbfs");
    j.value(-0.1);
    j.key("non_finite");
    j.value(static_cast<long long>(diag.nonFiniteCount));
    j.key("pass");
    j.value(pass);
    std::cout << j.finish() << std::endl;
    return pass ? 0 : 1;
}

void printHelp()
{
    std::cout << "vespera_cli --dump-params | --in file.wav --out out.wav [--param ID=VAL ...]\n"
                 "            | --null-test --in file.wav\n"
                 "            | --silence-test | --rt-alloc-test | --multi-sr-test\n"
                 "            | --hibernation-test | --limiter-test\n"
                 "            [--block N]\n";
}

} // namespace

int main(int argc, char** argv)
{
    Args args;
    for (int i = 1; i < argc; ++i)
    {
        const std::string a = argv[i];
        auto next = [&](std::string& target) {
            if (i + 1 < argc)
                target = argv[++i];
        };
        if (a == "--dump-params")
            args.mode = "dump-params";
        else if (a == "--null-test")
            args.mode = "null-test";
        else if (a == "--silence-test")
            args.mode = "silence-test";
        else if (a == "--rt-alloc-test")
            args.mode = "rt-alloc-test";
        else if (a == "--multi-sr-test")
            args.mode = "multi-sr-test";
        else if (a == "--hibernation-test")
            args.mode = "hibernation-test";
        else if (a == "--limiter-test")
            args.mode = "limiter-test";
        else if (a == "--in")
            next(args.in);
        else if (a == "--out")
            next(args.out);
        else if (a == "--json")
            next(args.json);
        else if (a == "--block" && i + 1 < argc)
            args.block = std::max(1, std::stoi(argv[++i]));
        else if (a == "--param" && i + 1 < argc)
        {
            const std::string kv = argv[++i];
            const std::size_t eq = kv.find('=');
            if (eq == std::string::npos)
            {
                std::cerr << "invalid --param (expected ID=VAL): " << kv << std::endl;
                return 2;
            }
            const std::string id = kv.substr(0, eq);
            const int idx = findParamIndex(id.c_str());
            if (idx < 0)
            {
                std::cerr << "unknown param ID: " << id << std::endl;
                return 2;
            }
            const std::string valueText = kv.substr(eq + 1);
            const auto& spec = kParamSpecs[static_cast<std::size_t>(idx)];
            float value = 0.0f;
            bool numeric = true;
            try
            {
                std::size_t consumed = 0;
                value = std::stof(valueText, &consumed);
                numeric = consumed == valueText.size();
            }
            catch (...)
            {
                numeric = false;
            }
            if (! numeric)
            {
                // Accept choice/bool labels (e.g. CORE_HARMONY=LOCK, ON/OFF).
                bool matched = false;
                if (spec.choiceLabels != nullptr)
                {
                    const std::string labels(spec.choiceLabels);
                    const std::string needle = escapeJson(valueText);
                    std::size_t pos = 0;
                    int labelIndex = 0;
                    while (pos <= labels.size())
                    {
                        const std::size_t bar = labels.find('|', pos);
                        const std::string token =
                            labels.substr(pos, bar == std::string::npos ? std::string::npos : bar - pos);
                        if (token == needle)
                        {
                            value = static_cast<float>(labelIndex);
                            matched = true;
                            break;
                        }
                        if (bar == std::string::npos)
                            break;
                        pos = bar + 1;
                        ++labelIndex;
                    }
                }
                if (! matched)
                {
                    std::cerr << "invalid value for " << id << ": " << valueText << std::endl;
                    return 2;
                }
            }
            args.params.emplace_back(idx, value);
            args.mode = args.mode.empty() ? "process" : args.mode;
        }
        else if (a == "--help" || a == "-h")
        {
            printHelp();
            return 0;
        }
    }

    if (args.mode.empty() && ! args.in.empty())
        args.mode = "process";

    if (args.mode == "dump-params")
        return runDump();
    if (args.mode == "process")
        return runProcess(args);
    if (args.mode == "null-test")
        return runNullTest(args);
    if (args.mode == "silence-test")
        return runSilenceTest(args);
    if (args.mode == "rt-alloc-test")
        return runRtAllocTest(args);
    if (args.mode == "multi-sr-test")
        return runMultiSrTest(args);
    if (args.mode == "hibernation-test")
        return runHibernationTest(args);
    if (args.mode == "limiter-test")
        return runLimiterTest(args);
    printHelp();
    return 2;
}
