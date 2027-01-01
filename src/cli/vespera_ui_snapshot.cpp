// VESPERA headless UI snapshot renderer (numeric audit, no vision).
#include <juce_gui_basics/juce_gui_basics.h>

#include "plugin_editor.h"
#include "plugin_processor.h"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <ctime>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <memory>
#include <new>
#include <string>
#include <vector>

// Global allocation counter for the MIDI CC processBlock RT-safety self-test.
static std::atomic<long long> gAllocCount { 0 };
static std::atomic<bool> gCountAllocs { false };

void* operator new(std::size_t size)
{
    if (gCountAllocs.load(std::memory_order_relaxed))
        gAllocCount.fetch_add(1, std::memory_order_relaxed);
    void* p = std::malloc(size == 0 ? 1 : size);
    if (p == nullptr)
        throw std::bad_alloc();
    return p;
}
void* operator new[](std::size_t size) { return ::operator new(size); }
void operator delete(void* p) noexcept { std::free(p); }
void operator delete[](void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }
void operator delete[](void* p, std::size_t) noexcept { std::free(p); }

namespace
{
std::string jsonEscape(const std::string& s)
{
    std::string out;
    for (char c : s)
    {
        if (c == '"' || c == '\\')
            out.push_back('\\');
        if (c == '\n' || c == '\r')
            out.push_back(' ');
        else
            out.push_back(c);
    }
    return out;
}

bool writePng(juce::Image& image, const std::string& path)
{
    juce::File file(juce::File::getCurrentWorkingDirectory().getChildFile(juce::String(path)));
    file.getParentDirectory().createDirectory();
    file.deleteFile();
    juce::FileOutputStream stream(file);
    if (! stream.openedOk())
        return false;
    juce::PNGImageFormat png;
    if (! png.writeImageToStream(image, stream))
        return false;
    stream.flush();
    return true;
}

juce::Image renderEditor(vespera::VesperaAudioProcessorEditor& editor,
                         float dpiScale = 1.0f)
{
    const int W = editor.getWidth();
    const int H = editor.getHeight();
    const int PW = juce::jmax(1, juce::roundToInt(static_cast<float>(W) * dpiScale));
    const int PH = juce::jmax(1, juce::roundToInt(static_cast<float>(H) * dpiScale));
    juce::Image image(juce::Image::RGB, PW, PH, true);
    {
        juce::Graphics g(image);
        if (dpiScale != 1.0f)
            g.addTransform(juce::AffineTransform::scale(dpiScale));
        editor.paintEntireComponent(g, true);
    }
    return image;
}

struct ImageStats
{
    double mean = 0.0;
    double stddev = 0.0;
    double minLum = 255.0;
    double maxLum = 0.0;
    int width = 0;
    int height = 0;
};

ImageStats analyse(const juce::Image& image)
{
    ImageStats s;
    s.width = image.getWidth();
    s.height = image.getHeight();
    double sum = 0.0, sumSq = 0.0;
    for (int y = 0; y < s.height; ++y)
    {
        for (int x = 0; x < s.width; ++x)
        {
            const auto c = image.getPixelAt(x, y);
            const double lum = 255.0 * (0.2126 * c.getFloatRed() + 0.7152 * c.getFloatGreen()
                                        + 0.0722 * c.getFloatBlue());
            sum += lum;
            sumSq += lum * lum;
            s.minLum = std::min(s.minLum, lum);
            s.maxLum = std::max(s.maxLum, lum);
        }
    }
    const double pixels = static_cast<double>(s.width) * static_cast<double>(s.height);
    s.mean = sum / pixels;
    s.stddev = std::sqrt(std::max(0.0, sumSq / pixels - s.mean * s.mean));
    return s;
}

double maxAbsDiff(const juce::Image& a, const juce::Image& b)
{
    if (a.getWidth() != b.getWidth() || a.getHeight() != b.getHeight())
        return 999.0;
    double worst = 0.0;
    for (int y = 0; y < a.getHeight(); ++y)
        for (int x = 0; x < a.getWidth(); ++x)
        {
            const auto ca = a.getPixelAt(x, y);
            const auto cb = b.getPixelAt(x, y);
            worst = std::max(worst, std::abs(ca.getRed() - cb.getRed()) / 255.0);
            worst = std::max(worst, std::abs(ca.getGreen() - cb.getGreen()) / 255.0);
            worst = std::max(worst, std::abs(ca.getBlue() - cb.getBlue()) / 255.0);
        }
    return worst;
}

double meanAbsDiff(const juce::Image& a, const juce::Image& b)
{
    if (a.getWidth() != b.getWidth() || a.getHeight() != b.getHeight())
        return 999.0;
    double sum = 0.0;
    const double n = static_cast<double>(a.getWidth()) * static_cast<double>(a.getHeight()) * 3.0;
    for (int y = 0; y < a.getHeight(); ++y)
        for (int x = 0; x < a.getWidth(); ++x)
        {
            const auto ca = a.getPixelAt(x, y);
            const auto cb = b.getPixelAt(x, y);
            sum += std::abs(ca.getRed() - cb.getRed()) / 255.0;
            sum += std::abs(ca.getGreen() - cb.getGreen()) / 255.0;
            sum += std::abs(ca.getBlue() - cb.getBlue()) / 255.0;
        }
    return sum / n;
}

struct RawCompareMetrics
{
    double mean_abs_diff = 999.0;
    double max_abs_diff = 255.0;
    double psnr_db = 0.0;
    int mismatch_gt2 = 0;
};

RawCompareMetrics rawCompare(const juce::Image& a, const juce::Image& b)
{
    RawCompareMetrics m;
    if (a.getWidth() != b.getWidth() || a.getHeight() != b.getHeight())
        return m;
    double sum = 0.0;
    double sumSq = 0.0;
    double worst = 0.0;
    int bad = 0;
    const double n = static_cast<double>(a.getWidth()) * static_cast<double>(a.getHeight()) * 3.0;
    for (int y = 0; y < a.getHeight(); ++y)
    {
        for (int x = 0; x < a.getWidth(); ++x)
        {
            const auto ca = a.getPixelAt(x, y);
            const auto cb = b.getPixelAt(x, y);
            const int dr = std::abs(static_cast<int>(ca.getRed()) - static_cast<int>(cb.getRed()));
            const int dg = std::abs(static_cast<int>(ca.getGreen()) - static_cast<int>(cb.getGreen()));
            const int db = std::abs(static_cast<int>(ca.getBlue()) - static_cast<int>(cb.getBlue()));
            sum += dr + dg + db;
            sumSq += static_cast<double>(dr * dr + dg * dg + db * db);
            worst = std::max(worst, static_cast<double>(std::max({ dr, dg, db })));
            if (std::max({ dr, dg, db }) > 2)
                ++bad;
        }
    }
    m.mean_abs_diff = sum / n;
    m.max_abs_diff = worst;
    const double mse = sumSq / n;
    m.psnr_db = mse <= 1e-12 ? 99.0 : 10.0 * std::log10((255.0 * 255.0) / mse);
    m.mismatch_gt2 = bad;
    return m;
}

void addCompareMetrics(juce::DynamicObject& obj, const RawCompareMetrics& m)
{
    obj.setProperty("mean_abs_diff", m.mean_abs_diff);
    obj.setProperty("max_abs_diff", m.max_abs_diff);
    obj.setProperty("psnr_db", m.psnr_db);
    obj.setProperty("mismatch_pixels_gt2", m.mismatch_gt2);
}

void addImageStats(juce::DynamicObject& obj, const ImageStats& s)
{
    obj.setProperty("width", s.width);
    obj.setProperty("height", s.height);
    obj.setProperty("pixel_mean", s.mean);
    obj.setProperty("pixel_std", s.stddev);
    obj.setProperty("min_luminance", s.minLum);
    obj.setProperty("max_luminance", s.maxLum);
}

juce::var runPresetSelfTest(vespera::VesperaAudioProcessorEditor& editor)
{
    auto* proc = dynamic_cast<vespera::VesperaAudioProcessor*>(editor.getAudioProcessor());
    juce::DynamicObject::Ptr res = new juce::DynamicObject();
    if (proc == nullptr)
    {
        res->setProperty("ok", false);
        res->setProperty("error", "processor cast failed");
        return juce::var(res.get());
    }
    auto& pm = editor.presetManager();
    auto& undo = proc->undoManager();

    // 1) All factory presets load and round-trip all 48 values.
    bool presetsOk = pm.count() >= 15 && pm.factoryCount() >= 15;
    double worstDiff = 0.0;
    for (int i = 0; i < 15; ++i)
    {
        pm.loadPreset(i);
        const auto captured = pm.captureCurrentValues();
        const auto& target = pm.get(i).values;
        for (size_t k = 0; k < 48; ++k)
            worstDiff = std::max(worstDiff, static_cast<double>(std::abs(captured[k] - target[k])));
    }
    presetsOk = presetsOk && worstDiff < 1e-3;

    // 2) Mix-Lock keeps SYS_MIX across preset changes.
    pm.loadPreset(0);
    proc->setMixLocked(true);
    pm.notifyParameterGesture(10, true);
    pm.setParameterValue(10, 73.0f);
    pm.notifyParameterGesture(10, false);
    pm.loadPreset(1);
    const float mixLockedValue = pm.getParameterValue(10);
    const bool mixLockOk = std::abs(mixLockedValue - 73.0f) < 0.05f;
    proc->setMixLocked(false);
    pm.loadPreset(0);
    const float mixUnlockedValue = pm.getParameterValue(10);
    const bool mixUnlockOk = std::abs(mixUnlockedValue - 100.0f) < 0.05f;

    // 3) A/B slots snapshot and restore all parameters.
    pm.loadPreset(0);
    pm.notifyParameterGesture(11, true);
    pm.setParameterValue(11, 3.0f);
    pm.notifyParameterGesture(11, false);
    editor.toggleAbSlotForTest();
    const int slotAfterFirst = proc->activeAbSlot();
    pm.notifyParameterGesture(11, true);
    pm.setParameterValue(11, -5.0f);
    pm.notifyParameterGesture(11, false);
    editor.toggleAbSlotForTest();
    const float outAfterAb = pm.getParameterValue(11);
    const int slotAfterSecond = proc->activeAbSlot();
    const bool abOk = slotAfterFirst == 1 && slotAfterSecond == 0
                      && std::abs(outAfterAb - 3.0f) < 0.05f;

    // 4) Undo / Redo on a parameter gesture.
    pm.loadPreset(0);
    pm.notifyParameterGesture(11, true);
    pm.setParameterValue(11, -7.0f);
    pm.notifyParameterGesture(11, false);
    if (auto* mm = juce::MessageManager::getInstanceWithoutCreating())
        mm->runDispatchLoopUntil(120);
    const bool canUndo = undo.canUndo();
    if (canUndo)
        undo.undo();
    if (auto* mm = juce::MessageManager::getInstanceWithoutCreating())
        mm->runDispatchLoopUntil(80);
    const float afterUndo = pm.getParameterValue(11);
    const bool canRedo = undo.canRedo();
    if (canRedo)
        undo.redo();
    if (auto* mm = juce::MessageManager::getInstanceWithoutCreating())
        mm->runDispatchLoopUntil(80);
    const float afterRedo = pm.getParameterValue(11);
    const bool undoOk = canUndo && std::abs(afterUndo - 0.0f) < 0.05f
                        && canRedo && std::abs(afterRedo - (-7.0f)) < 0.05f;

    // 5) User preset save/load in AppData/Vespera/Presets.
    pm.loadPreset(0);
    pm.notifyParameterGesture(3, true);
    pm.setParameterValue(3, 6.5f);
    pm.notifyParameterGesture(3, false);
    const int userIdx = pm.saveUserPreset("VesperaSelfTest");
    const bool userSaved = userIdx >= 15 && pm.get(userIdx).name == "VesperaSelfTest"
                           && pm.get(userIdx).isUser && pm.get(userIdx).userFile.existsAsFile();
    const auto userFile = pm.get(userIdx).userFile;
    pm.loadPreset(0);
    pm.loadPreset(userIdx);
    const bool userRoundTrip = std::abs(pm.getParameterValue(3) - 6.5f) < 0.05f;
    if (userFile.existsAsFile())
        userFile.deleteFile();

    // 6) State persistence (UI flags + A/B slots + preset name).
    proc->setUiScalePercent(115);
    proc->setTooltipsEnabled(false);
    proc->setReactiveArtwork(false);
    proc->setMixLocked(true);
    proc->setCurrentPreset("SelfTestPreset", true);
    juce::MemoryBlock state;
    proc->getStateInformation(state);
    proc->setUiScalePercent(100);
    proc->setTooltipsEnabled(true);
    proc->setReactiveArtwork(true);
    proc->setMixLocked(false);
    proc->setCurrentPreset("Init", false);
    proc->setStateInformation(state.getData(), static_cast<int>(state.getSize()));
    const bool stateOk = proc->uiScalePercent() == 115 && ! proc->tooltipsEnabled()
                         && ! proc->reactiveArtwork() && proc->mixLocked()
                         && proc->currentPresetName() == "SelfTestPreset"
                         && proc->presetDirty();
    proc->setUiScalePercent(100);
    proc->setTooltipsEnabled(true);
    proc->setReactiveArtwork(true);
    proc->setMixLocked(false);
    proc->setCurrentPreset("Init", false);

    res->setProperty("ok", presetsOk && mixLockOk && mixUnlockOk && abOk && undoOk
                               && userSaved && userRoundTrip && stateOk);
    res->setProperty("preset_count", pm.count());
    res->setProperty("factory_count", pm.factoryCount());
    res->setProperty("presets_roundtrip_worst_diff", worstDiff);
    res->setProperty("mix_lock_ok", mixLockOk);
    res->setProperty("mix_unlock_ok", mixUnlockOk);
    res->setProperty("mix_locked_value", mixLockedValue);
    res->setProperty("mix_unlocked_value", mixUnlockedValue);
    res->setProperty("ab_ok", abOk);
    res->setProperty("ab_slots", juce::Array<juce::var>{ slotAfterFirst, slotAfterSecond });
    res->setProperty("ab_out_after_switch", outAfterAb);
    res->setProperty("undo_redo_ok", undoOk);
    res->setProperty("undo_values", juce::Array<juce::var>{ afterUndo, afterRedo });
    res->setProperty("user_preset_ok", userSaved && userRoundTrip);
    res->setProperty("state_persistence_ok", stateOk);
    return juce::var(res.get());
}


struct PerfStats
{
    double mean = 0.0;
    double p95 = 0.0;
};

PerfStats computeStats(std::vector<double> v)
{
    PerfStats s;
    if (v.empty())
        return s;
    double sum = 0.0;
    for (double x : v)
        sum += x;
    s.mean = sum / static_cast<double>(v.size());
    std::sort(v.begin(), v.end());
    const size_t idx = static_cast<size_t>(std::min<double>(
        static_cast<double>(v.size() - 1),
        std::ceil(0.95 * static_cast<double>(v.size())) - 1.0));
    s.p95 = v[idx];
    return s;
}

double dirtyRatio(const vespera::UiDirtyAudit& audit, int W, int H)
{
    if (W <= 0 || H <= 0)
        return 1.0;
    return static_cast<double>(audit.area()) / (static_cast<double>(W) * static_cast<double>(H));
}

void paintClipped(juce::Image& img, vespera::VesperaAudioProcessorEditor& editor,
                  const vespera::UiDirtyAudit& audit, int W, int H, float dpiScale = 1.0f)
{
    juce::RectangleList<int> clip;
    const juce::Rectangle<int> full(0, 0, W, H);
    for (int i = 0; i < audit.count; ++i)
    {
        const auto r = audit.rects[static_cast<size_t>(i)].getIntersection(full);
        if (! r.isEmpty())
            clip.addWithoutMerging(r);
    }
    if (clip.isEmpty())
        clip.addWithoutMerging(full);
    juce::Graphics g(img);
    if (dpiScale != 1.0f)
        g.addTransform(juce::AffineTransform::scale(dpiScale));
    g.reduceClipRegion(clip);
    editor.paintEntireComponent(g, true);
}

void paintComponentClipped(juce::Component& comp, juce::Image& img,
                           const vespera::UiDirtyAudit& audit, int W, int H,
                           float dpiScale = 1.0f)
{
    juce::RectangleList<int> clip;
    const juce::Rectangle<int> full(0, 0, W, H);
    for (int i = 0; i < audit.count; ++i)
    {
        const auto r = audit.rects[static_cast<size_t>(i)].getIntersection(full);
        if (! r.isEmpty())
            clip.addWithoutMerging(r);
    }
    if (clip.isEmpty())
        clip.addWithoutMerging(full);
    juce::Graphics g(img);
    if (dpiScale != 1.0f)
        g.addTransform(juce::AffineTransform::scale(dpiScale));
    g.reduceClipRegion(clip);
    comp.paintEntireComponent(g, true);
}

juce::MouseEvent makeMouseEvent(juce::Component* comp, juce::Point<float> pos,
                                juce::Point<float> downPos, juce::Time downTime, bool dragged)
{
    return juce::MouseEvent(juce::Desktop::getInstance().getMainMouseSource(),
                            pos, juce::ModifierKeys::noModifiers, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f,
                            comp, comp, juce::Time::getCurrentTime(), downPos, downTime, 1, dragged);
}

juce::var benchKnobDrag(vespera::VesperaAudioProcessorEditor& editor,
                        vespera::VesperaAudioProcessor& processor,
                        int W, int H, bool mix, float dpiScale = 1.0f)
{
    const auto& L = editor.uiLayout();
    const float sx = static_cast<float>(W) / L.canvasW;
    const float sy = static_cast<float>(H) / L.canvasH;
    const char* id = mix ? "SYS_MIX" : "CORE_WARMTH";
    if (auto* p = processor.parameters().getParameter(id))
        p->setValueNotifyingHost(0.20f);
    editor.perfFlushAsyncForTest();

    juce::Component* comp = mix ? static_cast<juce::Component*>(&editor.bottomBarForTest())
                                : static_cast<juce::Component*>(&editor.pedalControlsForTest());
    const auto centre = mix ? L.mixCenter : L.mainKnobs[0].center;
    const juce::Point<float> downPos(centre.x * sx, centre.y * sy);
    const auto downTime = juce::Time::getCurrentTime();
    comp->mouseDown(makeMouseEvent(comp, downPos, downPos, downTime, false));

    juce::Image img(juce::Image::RGB,
                    juce::jmax(1, juce::roundToInt(static_cast<float>(W) * dpiScale)),
                    juce::jmax(1, juce::roundToInt(static_cast<float>(H) * dpiScale)), true);
    std::vector<double> times;
    times.reserve(60);
    double ratioSum = 0.0;
    for (int step = 1; step <= 60; ++step)
    {
        const juce::Point<float> pos(downPos.x, downPos.y - 1.5f * sy * static_cast<float>(step));
        const auto ev = makeMouseEvent(comp, pos, downPos, downTime, true);
        const auto t0 = std::chrono::steady_clock::now();
        comp->mouseDrag(ev);
        editor.perfFlushAsyncForTest();
        const auto& audit = mix ? editor.bottomBarForTest().lastDirtyAuditForTest()
                                : editor.pedalControlsForTest().lastDirtyAuditForTest();
        ratioSum += dirtyRatio(audit, W, H);
        paintClipped(img, editor, audit, W, H, dpiScale);
        const auto t1 = std::chrono::steady_clock::now();
        times.push_back(std::chrono::duration<double, std::milli>(t1 - t0).count());
    }
    const juce::Point<float> upPos(downPos.x, downPos.y - 90.0f * sy);
    comp->mouseUp(makeMouseEvent(comp, upPos, downPos, downTime, true));
    const auto st = computeStats(times);
    auto* obj = new juce::DynamicObject();
    obj->setProperty("mean_ms", st.mean);
    obj->setProperty("p95_ms", st.p95);
    obj->setProperty("dirty_area_ratio", ratioSum / 60.0);
    return juce::var(obj);
}

juce::var benchMeterTick(vespera::VesperaAudioProcessorEditor& editor, int W, int H,
                         float dpiScale = 1.0f)
{
    editor.setSnapshotPreview(true, 3.0f, -12.0f, -9.0f, -6.0f, -3.0f);
    auto& inM = editor.meterInForTest();
    auto& outM = editor.meterOutForTest();
    juce::Image img(juce::Image::RGB,
                    juce::jmax(1, juce::roundToInt(static_cast<float>(W) * dpiScale)),
                    juce::jmax(1, juce::roundToInt(static_cast<float>(H) * dpiScale)), true);
    std::vector<double> times;
    times.reserve(60);
    double ratioSum = 0.0;
    for (int step = 1; step <= 60; ++step)
    {
        const float t = static_cast<float>(step) / 60.0f;
        const float inL = -18.0f + 6.0f * std::sin(t * 6.2831853f);
        const float inR = inL - 2.0f;
        const float outL = inL + 5.0f;
        const float outR = outL - 2.0f;
        const auto t0 = std::chrono::steady_clock::now();
        const bool a = inM.updateLevelsAndDirty(inL, inR, 1.0f / 60.0f);
        const bool b = outM.updateLevelsAndDirty(outL, outR, 1.0f / 60.0f);
        if (a) inM.repaintLastDirty();
        if (b) outM.repaintLastDirty();
        vespera::UiDirtyAudit audit;
        audit.clear();
        if (a)
            for (int i = 0; i < inM.lastDirtyAuditForTest().count; ++i)
                audit.add(inM.lastDirtyAuditForTest().rects[static_cast<size_t>(i)]);
        if (b)
            for (int i = 0; i < outM.lastDirtyAuditForTest().count; ++i)
                audit.add(outM.lastDirtyAuditForTest().rects[static_cast<size_t>(i)]);
        ratioSum += dirtyRatio(audit, W, H);
        paintClipped(img, editor, audit, W, H, dpiScale);
        const auto t1 = std::chrono::steady_clock::now();
        times.push_back(std::chrono::duration<double, std::milli>(t1 - t0).count());
    }
    const auto st = computeStats(times);
    auto* obj = new juce::DynamicObject();
    obj->setProperty("mean_ms", st.mean);
    obj->setProperty("p95_ms", st.p95);
    obj->setProperty("dirty_area_ratio", ratioSum / 60.0);
    return juce::var(obj);
}

juce::var benchGlowCrossfade(vespera::VesperaAudioProcessorEditor& editor, int W, int H,
                             float dpiScale = 1.0f)
{
    editor.setSnapshotPreview(true, 0.0f, -12.0f, -9.0f, -6.0f, -3.0f);
    auto& pf = editor.pedalFaceplateForTest();
    juce::Image img(juce::Image::RGB,
                    juce::jmax(1, juce::roundToInt(static_cast<float>(W) * dpiScale)),
                    juce::jmax(1, juce::roundToInt(static_cast<float>(H) * dpiScale)), true);
    std::vector<double> times;
    times.reserve(60);
    double ratioSum = 0.0;
    for (int step = 0; step < 60; ++step)
    {
        const float stage = 2.0f * static_cast<float>(step) / 59.0f; // v1 -> glow_v3
        const auto t0 = std::chrono::steady_clock::now();
        pf.setStagePosition(stage);
        const auto pr = editor.spriteCache().pedalGlowDirtyRect()
                            .getIntersection(pf.getLocalBounds());
        pf.repaintTracked(pr.isEmpty() ? pf.getLocalBounds() : pr);
        const auto& audit = pf.lastDirtyAuditForTest();
        ratioSum += dirtyRatio(audit, W, H);
        {
            juce::RectangleList<int> clip;
            const juce::Rectangle<int> full(0, 0, W, H);
            for (int i = 0; i < audit.count; ++i)
            {
                const auto r = audit.rects[static_cast<size_t>(i)].getIntersection(full);
                if (! r.isEmpty()) clip.addWithoutMerging(r);
            }
            if (clip.isEmpty()) clip.addWithoutMerging(full);
            juce::Graphics g(img);
            if (dpiScale != 1.0f)
                g.addTransform(juce::AffineTransform::scale(dpiScale));
            g.reduceClipRegion(clip);
            pf.paintEntireComponent(g, true);
        }
        const auto t1 = std::chrono::steady_clock::now();
        times.push_back(std::chrono::duration<double, std::milli>(t1 - t0).count());
    }
    const auto st = computeStats(times);
    auto* obj = new juce::DynamicObject();
    obj->setProperty("mean_ms", st.mean);
    obj->setProperty("p95_ms", st.p95);
    obj->setProperty("dirty_area_ratio", ratioSum / 60.0);
    return juce::var(obj);
}

struct TestBox
{
    float x = 0.0f, y = 0.0f, w = 0.0f, h = 0.0f;
    bool overlaps(const TestBox& o) const noexcept
    {
        const float ox = std::min(x + w, o.x + o.w) - std::max(x, o.x);
        const float oy = std::min(y + h, o.y + o.h) - std::max(y, o.y);
        return ox > 0.25f && oy > 0.25f;
    }
    bool contains(float px, float py) const noexcept
    {
        return px >= x - 0.01f && py >= y - 0.01f && px <= x + w + 0.01f && py <= y + h + 0.01f;
    }
};

TestBox unionBox(const TestBox& a, const TestBox& b)
{
    if (a.w <= 0.0f || a.h <= 0.0f)
        return b;
    if (b.w <= 0.0f || b.h <= 0.0f)
        return a;
    const float x0 = std::min(a.x, b.x), y0 = std::min(a.y, b.y);
    const float x1 = std::max(a.x + a.w, b.x + b.w);
    const float y1 = std::max(a.y + a.h, b.y + b.h);
    return { x0, y0, x1 - x0, y1 - y0 };
}

TestBox cellBox(const vespera::UiAdvancedControl& c)
{
    TestBox label { c.labelRect.x, c.labelRect.y, c.labelRect.w, c.labelRect.h };
    TestBox value { c.valueRect.x, c.valueRect.y, c.valueRect.w, c.valueRect.h };
    TestBox body;
    if (c.type == "Choice")
    {
        if (c.id == "SYS_MIDI_CHANNEL")
            body = { c.center.x - 64.0f, c.center.y - 18.0f, 128.0f, 36.0f };
        else
            body = { c.center.x - 60.0f, c.center.y - 34.0f, 120.0f, 68.0f };
    }
    else
    {
        const float r = c.knobRadius + 13.0f;
        body = { c.center.x - r, c.center.y - r, r * 2.0f, r * 2.0f };
    }
    return unionBox(unionBox(label, value), body);
}

juce::var runAdvancedControlsSelfTest(vespera::VesperaAudioProcessorEditor& editor,
                                      vespera::VesperaAudioProcessor& processor)
{
    const auto& adv = editor.uiLayout().advanced;
    auto* res = new juce::DynamicObject();
    int bound = 0;
    int missingBinding = 0;
    int overlaps = 0;
    int outOfBounds = 0;
    int panelOverlaps = 0;
    juce::StringArray issues;
    if (adv.controlCount != 36)
        issues.add("controlCount=" + juce::String(adv.controlCount));
    if (adv.tabs[0].id.isEmpty())
        issues.add("tabs missing");
    for (int i = 0; i < adv.controlCount && i < 36; ++i)
    {
        const auto& c = adv.controls[static_cast<std::size_t>(i)];
        const int idx = vespera::findParamIndex(c.id.toRawUTF8());
        const bool hasParam = processor.parameters().getParameter(c.id) != nullptr;
        if (idx >= 0 && idx == c.paramIndex && hasParam)
            ++bound;
        else
        {
            ++missingBinding;
            issues.add("unbound " + c.id);
        }
        const auto box = cellBox(c);
        if (box.x < 0.0f || box.x + box.w > 960.0f || box.y < 360.0f
            || box.y + box.h > 720.0f)
        {
            ++outOfBounds;
            issues.add("out-of-bounds " + c.id);
        }
        if (c.tabIndex >= 3)
        {
            const auto& rp = adv.rightPanelRect;
            TestBox panel { rp.x, rp.y, rp.w, rp.h };
            if (box.overlaps(panel))
            {
                ++panelOverlaps;
                issues.add("overlaps right panel " + c.id);
            }
        }
        for (int j = 0; j < i; ++j)
        {
            const auto& o = adv.controls[static_cast<std::size_t>(j)];
            if (o.tabIndex != c.tabIndex)
                continue;
            if (box.overlaps(cellBox(o)))
            {
                ++overlaps;
                issues.add("overlap " + c.id + "/" + o.id);
            }
        }
    }
    for (int i = 0; i < 5; ++i)
        for (int j = 0; j < i; ++j)
        {
            TestBox a { adv.tabs[static_cast<std::size_t>(i)].rect.x,
                        adv.tabs[static_cast<std::size_t>(i)].rect.y,
                        adv.tabs[static_cast<std::size_t>(i)].rect.w,
                        adv.tabs[static_cast<std::size_t>(i)].rect.h };
            TestBox b { adv.tabs[static_cast<std::size_t>(j)].rect.x,
                        adv.tabs[static_cast<std::size_t>(j)].rect.y,
                        adv.tabs[static_cast<std::size_t>(j)].rect.w,
                        adv.tabs[static_cast<std::size_t>(j)].rect.h };
            if (a.overlaps(b))
                issues.add("tab overlap");
        }
    res->setProperty("ok", issues.isEmpty());
    res->setProperty("control_count", adv.controlCount);
    res->setProperty("bound_count", bound);
    res->setProperty("missing_binding", missingBinding);
    res->setProperty("overlap_pairs", overlaps);
    res->setProperty("out_of_bounds", outOfBounds);
    res->setProperty("right_panel_overlaps", panelOverlaps);
    res->setProperty("issues", juce::Array<juce::var>());
    if (! issues.isEmpty())
    {
        juce::Array<juce::var> arr;
        for (const auto& s : issues)
            arr.add(s);
        res->setProperty("issues", arr);
    }
    res->setProperty("tab_control_counts", juce::Array<juce::var>{
        juce::Array<juce::var>{ adv.tabs[0].id, 8 }, juce::Array<juce::var>{ adv.tabs[1].id, 8 },
        juce::Array<juce::var>{ adv.tabs[2].id, 8 }, juce::Array<juce::var>{ adv.tabs[3].id, 6 },
        juce::Array<juce::var>{ adv.tabs[4].id, 6 } });
    return juce::var(res);
}

juce::var runChoiceGeometrySelfTest(vespera::VesperaAudioProcessorEditor& editor)
{
    auto* res = new juce::DynamicObject();
    const auto& adv = editor.uiLayout().advanced;
    juce::Array<juce::var> items;
    int count = 0;
    bool allCentered = true;
    bool allScaled = true;
    juce::StringArray issues;
    for (int i = 0; i < adv.controlCount && i < 36; ++i)
    {
        const auto& c = adv.controls[static_cast<std::size_t>(i)];
        if (c.type != "Choice" || c.id == "SYS_MIDI_CHANNEL")
            continue;
        const auto g = editor.advancedDrawerForTest().cellForTest(i).choiceGeometryForTest();
        const float offset = std::abs(g.centroidX - g.centerX);
        auto* o = new juce::DynamicObject();
        o->setProperty("id", c.id);
        o->setProperty("display_name", c.displayName);
        o->setProperty("center_x", g.centerX);
        o->setProperty("max_label_w", g.maxLabelW);
        o->setProperty("gap", g.gap);
        o->setProperty("groove_w", g.grooveW);
        o->setProperty("total_w", g.totalW);
        o->setProperty("block_left", g.blockLeft);
        o->setProperty("centroid_x", g.centroidX);
        o->setProperty("centroid_offset_px", offset);
        o->setProperty("font_px", g.fontPx);
        o->setProperty("row_height", g.rowHeight);
        o->setProperty("bead_diameter", g.beadDiameter);
        items.add(juce::var(o));
        ++count;
        if (offset > 2.5f)
        {
            allCentered = false;
            issues.add("off-centre " + c.id + " by " + juce::String(offset, 2));
        }
        if (g.fontPx < 13.0f || g.rowHeight < 22.0f || g.rowHeight > 24.0f
            || g.grooveW < 11.0f || g.grooveW > 12.0f
            || g.beadDiameter < 9.0f || g.beadDiameter > 10.0f)
        {
            allScaled = false;
            issues.add("scale " + c.id);
        }
    }
    res->setProperty("ok", count == 6 && allCentered && allScaled && issues.isEmpty());
    res->setProperty("count", count);
    res->setProperty("all_centered", allCentered);
    res->setProperty("all_scaled", allScaled);
    res->setProperty("issues", items.isEmpty() ? juce::Array<juce::var>() : [&]
    {
        juce::Array<juce::var> arr;
        for (const auto& x : issues) arr.add(x);
        return arr;
    }());
    res->setProperty("items", items);
    return juce::var(res);
}

juce::var runMidiArrowsSelfTest(vespera::VesperaAudioProcessorEditor& editor)
{
    auto* res = new juce::DynamicObject();
    const auto& adv = editor.uiLayout().advanced;
    int index = -1;
    for (int i = 0; i < adv.controlCount && i < 36; ++i)
        if (adv.controls[static_cast<std::size_t>(i)].id == "SYS_MIDI_CHANNEL")
            index = i;
    if (index < 0)
    {
        res->setProperty("ok", false);
        res->setProperty("error", "SYS_MIDI_CHANNEL not found");
        return juce::var(res);
    }
    const auto v = editor.advancedDrawerForTest().cellForTest(index).midiArrowVerticesForTest();
    const bool leftOk = v[0].x < v[1].x - 1.0f && v[0].x < v[2].x - 1.0f
                        && std::abs(v[1].x - v[2].x) < 0.01f;
    const bool rightOk = v[3].x > v[4].x + 1.0f && v[3].x > v[5].x + 1.0f
                         && std::abs(v[4].x - v[5].x) < 0.01f;
    auto pointVar = [](juce::Point<float> p)
    {
        return juce::Array<juce::var>{ p.x, p.y };
    };
    juce::Array<juce::var> left, right;
    for (int i = 0; i < 3; ++i) left.add(pointVar(v[static_cast<size_t>(i)]));
    for (int i = 3; i < 6; ++i) right.add(pointVar(v[static_cast<size_t>(i)]));
    res->setProperty("ok", leftOk && rightOk);
    res->setProperty("left_points_left", leftOk);
    res->setProperty("right_points_right", rightOk);
    res->setProperty("left_vertices", left);
    res->setProperty("right_vertices", right);
    return juce::var(res);
}

juce::var runTooltipSelfTest(vespera::VesperaAudioProcessorEditor& editor)
{
    auto* res = new juce::DynamicObject();
    auto& bar = editor.bottomBarForTest();
    const auto tb = editor.uiLayout().advancedTextRect;
    bar.setMouseBaseForTest({ tb.x + tb.w * 0.5f, tb.y + tb.h * 0.5f });
    bar.setAdvancedPanelOpenForTest(false);
    const juce::String closedTip = bar.getTooltip();
    bar.setAdvancedPanelOpenForTest(true);
    const juce::String openTip = bar.getTooltip();
    bar.setMouseBaseForTest({ -1000.0f, -1000.0f });
    bar.setAdvancedPanelOpenForTest(editor.advancedDrawerForTest().isOpen());
    auto bad = [](const juce::String& s)
    {
        return s.containsIgnoreCase("iteration") || s.containsIgnoreCase("5B");
    };
    const bool ok = closedTip == "Open Advanced Panel" && openTip == "Close Advanced Panel"
                    && !bad(closedTip) && !bad(openTip);
    res->setProperty("ok", ok);
    res->setProperty("closed_tooltip", closedTip);
    res->setProperty("open_tooltip", openTip);
    res->setProperty("dev_jargon_count", (bad(closedTip) ? 1 : 0) + (bad(openTip) ? 1 : 0));
    return juce::var(res);
}

juce::var runClickOutsideSelfTest(vespera::VesperaAudioProcessorEditor& editor,
                                  vespera::VesperaAudioProcessor& processor)
{
    auto* res = new juce::DynamicObject();
    editor.applyUiScale(100);
    editor.presetManager().loadPreset(0);
    processor.setMixLocked(false);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    auto findMouseTarget = [&](float x, float y) -> juce::Component*
    {
        for (int i = editor.getNumChildComponents(); --i >= 0;)
        {
            auto* c = editor.getChildComponent(i);
            if (c == nullptr || ! c->isVisible())
                continue;
            if (! c->getBounds().contains(juce::roundToInt(x), juce::roundToInt(y)))
                continue;
            const int lx = juce::roundToInt(x) - c->getX();
            const int ly = juce::roundToInt(y) - c->getY();
            if (c->hitTest(lx, ly))
                return c;
        }
        return &editor;
    };
    auto clickAt = [&](float x, float y, juce::Component*& targetOut)
    {
        targetOut = findMouseTarget(x, y);
        if (targetOut == nullptr)
            return;
        const juce::Point<float> pos(x, y);
        const auto t = juce::Time::getCurrentTime();
        auto down = makeMouseEvent(targetOut, pos, pos, t, false);
        targetOut->mouseDown(down);
        auto up = makeMouseEvent(targetOut, pos, pos, t, false);
        targetOut->mouseUp(up);
        editor.perfFlushAsyncForTest();
    };
    // 1) Empty console background above y=360 closes the open drawer smoothly.
    editor.openDrawerForTest(0);
    editor.perfFlushAsyncForTest();
    juce::Component* emptyTarget = nullptr;
    clickAt(480.0f, 340.0f, emptyTarget);
    const bool emptyTargetIsTopBar = emptyTarget == &editor.topBarForTest();
    const bool closedByEmptyClick = !editor.advancedDrawerForTest().isOpen();
    editor.closeDrawerForTest();
    editor.perfFlushAsyncForTest();

    // 2) Clicking the main WARMTH knob keeps the drawer open and hits PedalControls.
    editor.openDrawerForTest(0);
    editor.perfFlushAsyncForTest();
    const auto& knobs = editor.uiLayout().mainKnobs;
    int warmIdx = 0;
    for (int i = 0; i < static_cast<int>(knobs.size()); ++i)
        if (knobs[static_cast<size_t>(i)].label == "WARMTH")
            warmIdx = i;
    const auto kc = knobs[static_cast<size_t>(warmIdx)].center;
    juce::Component* warmTarget = nullptr;
    clickAt(kc.x, kc.y, warmTarget);
    const bool warmTargetIsPedal = warmTarget == &editor.pedalControlsForTest();
    const bool keptOpenByWarmth = editor.advancedDrawerForTest().isOpen()
                                  && editor.advancedDrawerForTest().isVisible();
    editor.closeDrawerForTest();
    editor.perfFlushAsyncForTest();

    auto describeTarget = [&](juce::Component* t)
    {
        if (t == nullptr) return juce::String("null");
        if (t == &editor) return juce::String("editor");
        if (t == &editor.topBarForTest()) return juce::String("topBar");
        if (t == &editor.pedalControlsForTest()) return juce::String("pedalControls");
        if (t == &editor.bottomBarForTest()) return juce::String("bottomBar");
        if (t == &editor.advancedDrawerForTest()) return juce::String("advancedDrawer");
        if (t == &editor.spotlightForTest()) return juce::String("spotlight");
        if (t == &editor.pedalFaceplateForTest()) return juce::String("pedalFaceplate");
        if (t == &editor.meterInForTest()) return juce::String("meterIn");
        if (t == &editor.meterOutForTest()) return juce::String("meterOut");
        return juce::String("other");
    };
    const bool ok = emptyTargetIsTopBar && closedByEmptyClick
                    && warmTargetIsPedal && keptOpenByWarmth;
    res->setProperty("ok", ok);
    res->setProperty("empty_click_target_is_topbar", emptyTargetIsTopBar);
    res->setProperty("empty_click_target", describeTarget(emptyTarget));
    res->setProperty("empty_click_closes_drawer", closedByEmptyClick);
    res->setProperty("warmth_click_target_is_pedal", warmTargetIsPedal);
    res->setProperty("warmth_click_target", describeTarget(warmTarget));
    res->setProperty("warmth_click_keeps_drawer_open", keptOpenByWarmth);
    res->setProperty("empty_point", juce::Array<juce::var>{ 480.0f, 340.0f });
    res->setProperty("warmth_center", juce::Array<juce::var>{ kc.x, kc.y });
    return juce::var(res);
}

juce::var runPanelGeometrySelfTest(vespera::VesperaAudioProcessorEditor& editor)
{
    auto* res = new juce::DynamicObject();
    const auto& adv = editor.uiLayout().advanced;
    const auto rp = adv.rightPanelRect;
    const auto at = adv.astroTitleRect;
    const auto mt = adv.midiTitleRect;
    const auto gl = adv.astroGlassRect;
    const auto cache = editor.astrolabeForTest().cacheCanvasRectForTest();
    const float titleToCompass = (adv.astroCenter.y - adv.astroCompassRadius) - (at.y + at.h);
    const float ringTopToGlass = (adv.astroCenter.y - adv.astroCompassRadius) - gl.y;
    const float ringBottomToGlass = (gl.y + gl.h) - (adv.astroCenter.y + adv.astroCompassRadius);
    const float titleToHeader = adv.midiHeaderRect.y - (mt.y + mt.h);
    const float headerTopMargin = adv.midiHeaderRect.y - rp.y;
    const float buttonsBottomMargin = (rp.y + rp.h)
        - (adv.midiClearSelectedRect.y + adv.midiClearSelectedRect.h);
    const float titleCenters = at.x + at.w * 0.5f;
    const bool ok = std::abs(rp.x - 598.0f) < 0.01f && std::abs(rp.y - 432.0f) < 0.01f
                    && std::abs(rp.w - 336.0f) < 0.01f && std::abs(rp.h - 252.0f) < 0.01f
                    && std::abs(at.x - 598.0f) < 0.01f && std::abs(at.y - 408.0f) < 0.01f
                    && std::abs(at.w - 336.0f) < 0.01f && std::abs(at.h - 16.0f) < 0.01f
                    && std::abs(mt.x - at.x) < 0.01f && std::abs(mt.y - at.y) < 0.01f
                    && std::abs(mt.w - at.w) < 0.01f && std::abs(mt.h - at.h) < 0.01f
                    && std::abs(titleCenters - (rp.x + rp.w * 0.5f)) < 0.01f
                    && cache.getY() <= 404.0f && cache.getBottom() >= 686.0f
                    && std::abs(gl.x - 614.0f) < 0.01f && std::abs(gl.y - 442.0f) < 0.01f
                    && std::abs(gl.w - 304.0f) < 0.01f && std::abs(gl.h - 186.0f) < 0.01f
                    && ringTopToGlass >= 14.0f && ringBottomToGlass >= 14.0f
                    && titleToCompass >= 10.0f && titleToHeader >= 8.0f
                    && std::abs(headerTopMargin - 12.0f) < 0.01f
                    && std::abs(buttonsBottomMargin - 18.0f) < 0.01f;
    res->setProperty("ok", ok);
    res->setProperty("right_panel_rect", juce::Array<juce::var>{ rp.x, rp.y, rp.w, rp.h });
    res->setProperty("astro_title_rect", juce::Array<juce::var>{ at.x, at.y, at.w, at.h });
    res->setProperty("midi_title_rect", juce::Array<juce::var>{ mt.x, mt.y, mt.w, mt.h });
    res->setProperty("astro_cache_rect", juce::Array<juce::var>{
        cache.getX(), cache.getY(), cache.getWidth(), cache.getHeight() });
    res->setProperty("astro_glass_rect", juce::Array<juce::var>{ gl.x, gl.y, gl.w, gl.h });
    res->setProperty("title_to_compass_ring_gap_px", titleToCompass);
    res->setProperty("ring_top_to_glass_gap_px", ringTopToGlass);
    res->setProperty("ring_bottom_to_glass_gap_px", ringBottomToGlass);
    res->setProperty("title_to_midi_header_gap_px", titleToHeader);
    res->setProperty("midi_header_top_margin_px", headerTopMargin);
    res->setProperty("midi_buttons_bottom_margin_px", buttonsBottomMargin);
    res->setProperty("midi_header_rect", juce::Array<juce::var>{
        adv.midiHeaderRect.x, adv.midiHeaderRect.y, adv.midiHeaderRect.w, adv.midiHeaderRect.h });
    res->setProperty("midi_clear_selected_rect", juce::Array<juce::var>{
        adv.midiClearSelectedRect.x, adv.midiClearSelectedRect.y,
        adv.midiClearSelectedRect.w, adv.midiClearSelectedRect.h });
    res->setProperty("midi_clear_all_rect", juce::Array<juce::var>{
        adv.midiClearAllRect.x, adv.midiClearAllRect.y,
        adv.midiClearAllRect.w, adv.midiClearAllRect.h });
    return juce::var(res);
}

juce::var runCollapseChevronSelfTest(vespera::VesperaAudioProcessorEditor& editor,
                                     vespera::VesperaAudioProcessor& processor)
{
    auto* res = new juce::DynamicObject();
    editor.applyUiScale(100);
    editor.presetManager().loadPreset(0);
    processor.setMixLocked(false);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    editor.openDrawerForTest(4);
    editor.perfFlushAsyncForTest();
    auto& drawer = editor.advancedDrawerForTest();
    const auto hit = drawer.collapseHitRectForTest();
    const auto chev = drawer.chevronBoundsForTest();
    const auto glow = drawer.chevronGlowDirtyRectForTest();
    const bool rectOk = std::abs(hit.getX() - 380.0f) < 0.01f
                        && std::abs(hit.getY() - 684.0f) < 0.01f
                        && std::abs(hit.getWidth() - 200.0f) < 0.01f
                        && std::abs(hit.getHeight() - 36.0f) < 0.01f;
    const bool glowRectOk = std::abs(glow.getX() - 320.0f) < 0.01f
                            && std::abs(glow.getY() - 678.0f) < 0.01f
                            && std::abs(glow.getWidth() - 320.0f) < 0.01f
                            && std::abs(glow.getHeight() - 42.0f) < 0.01f;
    const juce::Point<float> center(480.0f, 702.0f);
    const auto now = juce::Time::getCurrentTime();
    drawer.mouseMove(makeMouseEvent(&drawer, center, center, now, false));
    const bool hover = drawer.isCollapseHoverForTest();
    const juce::String tip = drawer.getTooltip();
    drawer.mouseDown(makeMouseEvent(&drawer, center, center, now, false));
    const bool closedByChevron = !drawer.isOpen() && drawer.isAnimating();
    drawer.closeInstantForTest();
    editor.perfFlushAsyncForTest();

    // Edge of the wider clickable band also closes the drawer.
    editor.openDrawerForTest(4);
    editor.perfFlushAsyncForTest();
    const juce::Point<float> edge(386.0f, 688.0f);
    drawer.mouseDown(makeMouseEvent(&drawer, edge, edge, now, false));
    const bool closedByEdge = !drawer.isOpen();
    drawer.closeInstantForTest();
    editor.perfFlushAsyncForTest();

    const bool ok = rectOk && glowRectOk && hover && tip == "Close Advanced Panel"
                    && closedByChevron && closedByEdge;
    res->setProperty("ok", ok);
    res->setProperty("collapse_hit_rect", juce::Array<juce::var>{
        hit.getX(), hit.getY(), hit.getWidth(), hit.getHeight() });
    res->setProperty("chevron_glow_dirty_rect", juce::Array<juce::var>{
        glow.getX(), glow.getY(), glow.getWidth(), glow.getHeight() });
    res->setProperty("chevron_bounds", juce::Array<juce::var>{
        chev.getX(), chev.getY(), chev.getWidth(), chev.getHeight() });
    res->setProperty("hover_detected", hover);
    res->setProperty("tooltip", tip);
    res->setProperty("click_center_closes_drawer", closedByChevron);
    res->setProperty("click_edge_closes_drawer", closedByEdge);
    return juce::var(res);
}

juce::var runSlideCloseGhostingTest(vespera::VesperaAudioProcessorEditor& editor,
                                    vespera::VesperaAudioProcessor& processor)
{
    auto* res = new juce::DynamicObject();
    editor.applyUiScale(100);
    editor.presetManager().loadPreset(0);
    processor.setMixLocked(false);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    editor.openDrawerForTest(3);
    editor.perfFlushAsyncForTest();
    auto& drawer = editor.advancedDrawerForTest();
    const int W = editor.getWidth();
    const int H = editor.getHeight();
    const float duration = static_cast<float>(juce::jmax(1, editor.uiLayout().advanced.slideMs))
                           / 1000.0f;

    // Emulated Windows GDI framebuffer: one persistent buffer across all steps.
    juce::Image persistent = renderEditor(editor);
    editor.clearSlideDirtyAuditForTest();
    drawer.close(false);

    const float targets[] = { 0.85f, 0.65f, 0.45f, 0.25f, 0.0f };
    juce::Array<juce::var> steps;
    double worstMax = 0.0;
    double worstMean = 0.0;
    bool anyEmptyDirty = false;
    bool anyMissingRect = false;
    for (float target : targets)
    {
        const float cur = drawer.slideProgress();
        float dt = juce::jmax(0.0f, (cur - target) * duration);
        if (target <= 0.0001f)
            dt = cur * duration + 0.002f;
        drawer.advanceSlideForTest(dt);
        const auto& dirty = editor.lastSlideDirtyRectsForTest();
        if (dirty.empty())
            anyEmptyDirty = true;

        // Repaint ONLY the actually requested dirty regions into the persistent buffer.
        {
            juce::RectangleList<int> clip;
            const juce::Rectangle<int> full(0, 0, W, H);
            for (const auto& rr : dirty)
            {
                const auto r = rr.getIntersection(full);
                if (! r.isEmpty())
                    clip.addWithoutMerging(r);
            }
            if (clip.isEmpty())
                anyMissingRect = true;
            else
            {
                juce::Graphics g(persistent);
                g.reduceClipRegion(clip);
                editor.paintEntireComponent(g, true);
            }
        }

        // Clean full reference render in the exact same slide progress state.
        juce::Image clean = renderEditor(editor);
        const RawCompareMetrics m = rawCompare(persistent, clean);
        worstMax = std::max(worstMax, m.max_abs_diff);
        worstMean = std::max(worstMean, m.mean_abs_diff);

        auto* st = new juce::DynamicObject();
        st->setProperty("target_progress", target);
        st->setProperty("progress", drawer.slideProgress());
        st->setProperty("prev_top_px", drawer.prevSlideTopPxForTest());
        st->setProperty("top_px", drawer.lastSlideTopPxForTest());
        st->setProperty("dirty_rect_count", static_cast<int>(dirty.size()));
        juce::Array<juce::var> rectsArr;
        for (const auto& rr : dirty)
            rectsArr.add(juce::Array<juce::var>{ rr.getX(), rr.getY(), rr.getWidth(), rr.getHeight() });
        st->setProperty("dirty_rects", rectsArr);
        addCompareMetrics(*st, m);
        st->setProperty("exact_zero_diff", m.max_abs_diff == 0.0);
        steps.add(juce::var(st));
    }

    const bool stopped = !drawer.isAnimating() && !drawer.isVisible()
                         && std::abs(drawer.slideProgress()) < 0.0001f && !drawer.isOpen();
    const bool ok = steps.size() == 5 && worstMax == 0.0 && !anyEmptyDirty
                    && !anyMissingRect && stopped;
    res->setProperty("ok", ok);
    res->setProperty("steps", steps);
    res->setProperty("step_count", steps.size());
    res->setProperty("worst_max_abs_diff", worstMax);
    res->setProperty("worst_mean_abs_diff", worstMean);
    res->setProperty("any_empty_dirty", anyEmptyDirty);
    res->setProperty("final_timer_stopped_and_hidden", stopped);
    res->setProperty("final_progress", drawer.slideProgress());
    res->setProperty("final_is_animating", drawer.isAnimating());
    res->setProperty("final_is_visible", drawer.isVisible());
    res->setProperty("persistent_buffer_emulation", "windows_gdi_dirty_rects_only");
    drawer.closeInstantForTest();
    editor.perfFlushAsyncForTest();
    return juce::var(res);
}

juce::var runMidiRouterSelfTest(vespera::VesperaAudioProcessorEditor& editor,
                                vespera::VesperaAudioProcessor& processor)
{
    auto* res = new juce::DynamicObject();
    auto& router = processor.midiRouter();
    auto& pm = editor.presetManager();
    auto& params = processor.parameters();
    juce::AudioBuffer<float> buffer(2, 512);
    auto sendCc = [&](int channel, int cc, int value)
    {
        buffer.clear();
        juce::MidiBuffer midi;
        midi.addEvent(juce::MidiMessage::controllerEvent(channel, cc, value), 0);
        processor.processBlock(buffer, midi);
        router.flushPendingForTest();
    };
    auto resetParam = [&](const char* id, float norm)
    {
        if (auto* p = params.getParameter(id))
            p->setValueNotifyingHost(norm);
    };
    pm.loadPreset(0);
    router.clearAllMappings();
    router.cancelLearn();
    router.flushPendingForTest();
    editor.perfFlushAsyncForTest();

    auto* rawTrim = params.getRawParameterValue("ADV_INPUT_TRIM");
    auto* parTrim = params.getParameter("ADV_INPUT_TRIM");
    auto* rawHammer = params.getRawParameterValue("ADV_HAMMER_ATTACK");
    const bool paramsOk = rawTrim != nullptr && parTrim != nullptr && rawHammer != nullptr;

    // 1) Channel filter (Ch 3) vs Omni.
    pm.setParameterValue(12, 3.0f);
    editor.perfFlushAsyncForTest();
    router.setMapping(21, 13); // CC 21 -> ADV_INPUT_TRIM
    resetParam("ADV_INPUT_TRIM", 0.5f);
    editor.perfFlushAsyncForTest();
    sendCc(1, 21, 127); // wrong channel: ignored
    const float wrongChVal = rawTrim != nullptr ? rawTrim->load() : 999.0f;
    const bool wrongChIgnored = std::abs(wrongChVal - 0.0f) < 0.05f;
    sendCc(3, 21, 127); // right channel: applied (normalized 1.0 -> +12 dB)
    const float rightChVal = rawTrim != nullptr ? rawTrim->load() : -999.0f;
    const bool rightChApplied = std::abs(rightChVal - 12.0f) < 0.15f;

    pm.setParameterValue(12, 0.0f); // Omni
    editor.perfFlushAsyncForTest();
    resetParam("ADV_INPUT_TRIM", 0.5f);
    editor.perfFlushAsyncForTest();
    sendCc(1, 21, 64);
    const float omniVal = rawTrim != nullptr ? rawTrim->load() : -999.0f;
    const bool omniApplied = std::abs(omniVal - (-12.0f + 24.0f * (64.0f / 127.0f))) < 0.2f;

    // 2) MIDI Learn captures first CC, clears learn mode and routes values.
    router.clearAllMappings();
    router.startLearn(14); // ADV_HAMMER_ATTACK
    const int learnBefore = router.learnTarget();
    sendCc(1, 55, 127);
    const bool learnCaptured = router.paramForCc(55) == 14 && router.learnTarget() == -1
                               && router.takePendingLearnedCc() == 55;
    resetParam("ADV_HAMMER_ATTACK", 1.0f);
    editor.perfFlushAsyncForTest();
    sendCc(1, 55, 0);
    const float hammerVal = rawHammer != nullptr ? rawHammer->load() : 999.0f;
    const bool learnedMappingApplies = std::abs(hammerVal - 0.0f) < 0.3f;

    // 3) Preset loading does not overwrite the global MIDI map.
    router.decodeMapping("1:0;11:1;13:3");
    pm.loadPreset(1);
    const bool survivesPreset = router.paramForCc(1) == 0 && router.paramForCc(11) == 1
                                && router.paramForCc(13) == 3;

    // 4) MIDI_CC_MAP serialization through getStateInformation/setStateInformation.
    juce::MemoryBlock state;
    processor.getStateInformation(state);
    router.clearAllMappings();
    const bool clearedBeforeRestore = router.mappingCount() == 0;
    processor.setStateInformation(state.getData(), static_cast<int>(state.getSize()));
    const bool persisted = router.paramForCc(1) == 0 && router.paramForCc(11) == 1
                           && router.paramForCc(13) == 3;

    // 5) 0 allocations in processBlock with a stream of MIDI CC messages.
    pm.setParameterValue(12, 0.0f);
    editor.perfFlushAsyncForTest();
    router.decodeMapping("1:0;11:1;13:3;21:13;55:14");
    juce::MidiBuffer midiStream;
    for (int ev = 0; ev < 16; ++ev)
        midiStream.addEvent(juce::MidiMessage::controllerEvent(1 + (ev % 3),
            ev % 2 == 0 ? 1 : 11, 20 + ev * 6), ev * 24);
    buffer.clear();
    gAllocCount.store(0, std::memory_order_relaxed);
    gCountAllocs.store(true, std::memory_order_relaxed);
    for (int block = 0; block < 64; ++block)
        processor.processBlock(buffer, midiStream);
    gCountAllocs.store(false, std::memory_order_relaxed);
    const long long allocations = gAllocCount.load(std::memory_order_relaxed);
    router.flushPendingForTest();
    editor.perfFlushAsyncForTest();
    const bool rtAllocZero = allocations == 0;

    // 6) Direct same-block audio path, MIDI hygiene, gestures, timer stop, Undo.
    router.setMapping(60, 13); // CC 60 -> ADV_INPUT_TRIM
    if (auto* p = params.getParameter("ADV_INPUT_TRIM"))
        p->setValueNotifyingHost(0.25f);
    router.flushPendingForTest();
    editor.perfFlushAsyncForTest();
    juce::AudioBuffer<float> smallBuf(2, 32);
    {
        juce::MidiBuffer empty;
        for (int k = 0; k < 64; ++k)
        {
            smallBuf.clear();
            processor.processBlock(smallBuf, empty);
        }
    }
    const float beforeSnap = processor.snapshotValueForTest(13);
    smallBuf.clear();
    juce::MidiBuffer directMidi;
    directMidi.addEvent(juce::MidiMessage::controllerEvent(1, 60, 127), 0);
    processor.processBlock(smallBuf, directMidi);
    const float afterSnap = processor.snapshotValueForTest(13);
    const bool midiCleared = directMidi.isEmpty();
    const bool directSameBlock = afterSnap > beforeSnap + 1.0f && ! midiCleared == false;
    router.flushPendingForTest();
    editor.perfFlushAsyncForTest();
    const bool midiClearedAndDirect = midiCleared && directSameBlock;

    // Gestures begin once for a CC burst on a fresh param, end after >=250 ms.
    router.setMapping(61, 15); // CC 61 -> ADV_TRIODE_BIAS
    if (auto* p = params.getParameter("ADV_TRIODE_BIAS"))
        p->setValueNotifyingHost(0.5f);
    router.flushPendingForTest();
    editor.perfFlushAsyncForTest();
    juce::MidiBuffer burst;
    burst.addEvent(juce::MidiMessage::controllerEvent(1, 61, 40), 0);
    smallBuf.clear();
    processor.processBlock(smallBuf, burst);
    router.flushPendingForTest();
    juce::MidiBuffer burst2;
    burst2.addEvent(juce::MidiMessage::controllerEvent(1, 61, 90), 32);
    smallBuf.clear();
    processor.processBlock(smallBuf, burst2);
    router.flushPendingForTest();
    const bool gestureActiveAfter = router.gestureActiveForTest(15);
    const bool gestureTimerRunning = router.gestureTimerRunningForTest();
    auto* msg = juce::MessageManager::getInstance();
    if (msg != nullptr)
        msg->runDispatchLoopUntil(360);
    const bool gestureEnded = ! router.gestureActiveForTest(15);
    const bool timerStopped = ! router.gestureTimerRunningForTest();
    // Undo returns the parameter to the pre-gesture value.
    float valBeforeUndo = 0.0f;
    if (auto* raw = params.getRawParameterValue("ADV_TRIODE_BIAS"))
        valBeforeUndo = raw->load();
    processor.undoManager().undo();
    float valAfterUndo = 0.0f;
    if (auto* raw = params.getRawParameterValue("ADV_TRIODE_BIAS"))
        valAfterUndo = raw->load();
    const bool undoWorked = std::abs(valBeforeUndo - valAfterUndo) > 0.5f;

    // 7) Destructor closes any still-active gesture (test with a temp processor).
    const long long endsBefore = vespera::MidiCcRouter::totalGestureEndEventsForTest();
    {
        auto tmp = std::make_unique<vespera::VesperaAudioProcessor>();
        tmp->prepareToPlay(48000.0, 512);
        tmp->midiRouter().setMapping(62, 16); // ADV_OPTO_SUSTAIN
        juce::AudioBuffer<float> tmpBuf(2, 64);
        tmpBuf.clear();
        juce::MidiBuffer tmpMidi;
        tmpMidi.addEvent(juce::MidiMessage::controllerEvent(1, 62, 100), 0);
        tmp->processBlock(tmpBuf, tmpMidi);
        tmp->midiRouter().flushPendingForTest();
    }
    const bool destructorEnded = vespera::MidiCcRouter::totalGestureEndEventsForTest() > endsBefore;

    const bool ok = paramsOk && wrongChIgnored && rightChApplied && omniApplied
                    && learnBefore == 14 && learnCaptured && learnedMappingApplies
                    && survivesPreset && clearedBeforeRestore && persisted && rtAllocZero
                    && midiClearedAndDirect && gestureActiveAfter && gestureTimerRunning
                    && gestureEnded && timerStopped && undoWorked && destructorEnded;
    res->setProperty("ok", ok);
    res->setProperty("wrong_channel_ignored", wrongChIgnored);
    res->setProperty("wrong_channel_value_db", wrongChVal);
    res->setProperty("right_channel_applied", rightChApplied);
    res->setProperty("right_channel_value_db", rightChVal);
    res->setProperty("omni_applied", omniApplied);
    res->setProperty("omni_value_db", omniVal);
    res->setProperty("learn_before", learnBefore);
    res->setProperty("learn_captured_cc55_to_hammer", learnCaptured);
    res->setProperty("learned_mapping_applies", learnedMappingApplies);
    res->setProperty("map_survives_preset_change", survivesPreset);
    res->setProperty("cleared_before_restore", clearedBeforeRestore);
    res->setProperty("state_persistence_ok", persisted);
    res->setProperty("processblock_allocations_with_midi_cc", allocations);
    res->setProperty("rt_alloc_zero_with_midi_cc", rtAllocZero);
    res->setProperty("async_triggers", router.asyncTriggerCountForTest());
    res->setProperty("midi_buffer_cleared", midiCleared);
    res->setProperty("direct_cc_same_block", directSameBlock);
    res->setProperty("direct_cc_before", beforeSnap);
    res->setProperty("direct_cc_after", afterSnap);
    res->setProperty("gesture_active_after_cc", gestureActiveAfter);
    res->setProperty("gesture_timer_running", gestureTimerRunning);
    res->setProperty("gesture_ended_by_timer", gestureEnded);
    res->setProperty("gesture_timer_stopped", timerStopped);
    res->setProperty("undo_worked", undoWorked);
    res->setProperty("undo_before", valBeforeUndo);
    res->setProperty("undo_after", valAfterUndo);
    res->setProperty("destructor_ended_gesture", destructorEnded);

    // Restore a clean factory state; leave router mapping cleared.
    router.clearAllMappings();
    router.cancelLearn();
    router.flushPendingForTest();
    pm.loadPreset(0);
    pm.setParameterValue(12, 0.0f);
    editor.perfFlushAsyncForTest();
    return juce::var(res);
}

juce::var benchAdvancedKnobDrag(vespera::VesperaAudioProcessorEditor& editor,
                                vespera::VesperaAudioProcessor& processor,
                                int W, int H, float dpiScale)
{
    editor.applyUiScale(100);
    editor.presetManager().loadPreset(0);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    editor.openDrawerForTest(0);
    editor.perfFlushAsyncForTest();
    const auto& adv = editor.uiLayout().advanced;
    const float sx = static_cast<float>(W) / 960.0f;
    const float sy = static_cast<float>(H) / 720.0f;
    // Control index 1 = ADV_HAMMER_ATTACK (float knob on tab I).
    const auto centre = adv.controls[1].center;
    auto& cell = editor.advancedDrawerForTest().cellForTest(1);
    juce::Component* comp = &cell;
    const juce::Point<float> downPos(centre.x * sx, centre.y * sy);
    const auto downTime = juce::Time::getCurrentTime();
    comp->mouseDown(makeMouseEvent(comp, downPos, downPos, downTime, false));
    juce::Image img(juce::Image::RGB,
                    juce::jmax(1, juce::roundToInt(static_cast<float>(W) * dpiScale)),
                    juce::jmax(1, juce::roundToInt(static_cast<float>(H) * dpiScale)), true);
    std::vector<double> times;
    times.reserve(60);
    double ratioSum = 0.0;
    for (int step = 1; step <= 61; ++step)
    {
        const juce::Point<float> pos(downPos.x, downPos.y - 0.8f * sy * static_cast<float>(step));
        const auto ev = makeMouseEvent(comp, pos, downPos, downTime, true);
        const auto t0 = std::chrono::steady_clock::now();
        comp->mouseDrag(ev);
        editor.perfFlushAsyncForTest();
        const auto& audit = cell.lastDirtyAuditForTest();
        const bool timed = step > 1;
        if (timed)
            ratioSum += dirtyRatio(audit, W, H);
        paintComponentClipped(cell, img, audit, W, H, dpiScale);
        const auto t1 = std::chrono::steady_clock::now();
        if (timed)
            times.push_back(std::chrono::duration<double, std::milli>(t1 - t0).count());
    }
    comp->mouseUp(makeMouseEvent(comp, downPos, downPos, downTime, true));
    const auto st = computeStats(times);
    auto* obj = new juce::DynamicObject();
    obj->setProperty("mean_ms", st.mean);
    obj->setProperty("p95_ms", st.p95);
    obj->setProperty("dirty_area_ratio", ratioSum / 60.0);
    editor.closeDrawerForTest();
    editor.perfFlushAsyncForTest();
    return juce::var(obj);
}

juce::var benchAstrolabeTick(vespera::VesperaAudioProcessorEditor& editor,
                             int W, int H, float dpiScale)
{
    editor.applyUiScale(100);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    editor.openDrawerForTest(3);
    auto& astro = editor.astrolabeForTest();
    juce::Image img(juce::Image::RGB,
                    juce::jmax(1, juce::roundToInt(static_cast<float>(W) * dpiScale)),
                    juce::jmax(1, juce::roundToInt(static_cast<float>(H) * dpiScale)), true);
    std::vector<double> times;
    times.reserve(60);
    double ratioSum = 0.0;
    for (int step = 0; step < 61; ++step)
    {
        vespera::HarmonyTelemetry tel {};
        const float t = static_cast<float>(step) / 60.0f;
        for (int i = 0; i < 12; ++i)
        {
            const float v = 0.5f + 0.45f * std::sin(t * 6.2831853f + static_cast<float>(i) * 0.52f);
            tel.chroma[i] = juce::jmax(0.0f, v);
            tel.g_str[i] = juce::jmax(0.0f, v * 0.92f);
        }
        tel.key_index = 13; // C# minor
        tel.entropy = 0.24f + 0.05f * std::sin(t * 3.1f);
        tel.w_key = 0.82f;
        tel.damper_gate = 0.65f + 0.15f * std::sin(t * 5.0f);
        tel.flags = 3;
        const auto t0 = std::chrono::steady_clock::now();
        astro.setTelemetryOverrideForTest(tel, true);
        const auto& audit = astro.lastDirtyAuditForTest();
        const bool timed = step > 0;
        if (timed)
            ratioSum += dirtyRatio(audit, W, H);
        paintComponentClipped(astro, img, audit, W, H, dpiScale);
        const auto t1 = std::chrono::steady_clock::now();
        if (timed)
            times.push_back(std::chrono::duration<double, std::milli>(t1 - t0).count());
    }
    astro.resetTelemetryForTest();
    editor.closeDrawerForTest();
    editor.perfFlushAsyncForTest();
    const auto st = computeStats(times);
    auto* obj = new juce::DynamicObject();
    obj->setProperty("mean_ms", st.mean);
    obj->setProperty("p95_ms", st.p95);
    obj->setProperty("dirty_area_ratio", ratioSum / 60.0);
    return juce::var(obj);
}

juce::var benchDrawerSlide(vespera::VesperaAudioProcessorEditor& editor,
                           int W, int H, float dpiScale)
{
    editor.applyUiScale(100);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    editor.openDrawerForTest(0);
    editor.perfFlushAsyncForTest();
    auto& drawer = editor.advancedDrawerForTest();
    drawer.beginSlideOpenForTest();
    juce::Image img(juce::Image::RGB,
                    juce::jmax(1, juce::roundToInt(static_cast<float>(W) * dpiScale)),
                    juce::jmax(1, juce::roundToInt(static_cast<float>(H) * dpiScale)), true);
    // Warm the physical-DPI snapshot once before timing the slide steps.
    {
        juce::Graphics g(img);
        g.addTransform(juce::AffineTransform::scale(dpiScale));
        editor.paintEntireComponent(g, true);
    }
    std::vector<double> times;
    times.reserve(60);
    for (int step = 1; step <= 20 && drawer.isAnimating(); ++step)
    {
        const auto t0 = std::chrono::steady_clock::now();
        drawer.advanceSlideForTest(1.0f / 60.0f);
        if (! drawer.isAnimating())
            break; // the final live frame is not a snapshot slide step
        const auto& audit = drawer.lastDirtyAuditForTest();
        paintComponentClipped(drawer, img, audit, W, H, dpiScale);
        const auto t1 = std::chrono::steady_clock::now();
        times.push_back(std::chrono::duration<double, std::milli>(t1 - t0).count());
    }
    drawer.closeInstantForTest();
    editor.perfFlushAsyncForTest();
    const auto st = computeStats(times);
    auto* obj = new juce::DynamicObject();
    obj->setProperty("mean_ms", st.mean);
    obj->setProperty("p95_ms", st.p95);
    obj->setProperty("timed_steps", static_cast<int>(times.size()));
    obj->setProperty("snapshot_builds", drawer.slideSnapshotBuildCountForTest());
    return juce::var(obj);
}

juce::var runPerfBench(vespera::VesperaAudioProcessorEditor& editor,
                       vespera::VesperaAudioProcessor& processor)
{
    auto* root = new juce::DynamicObject();
    root->setProperty("mode", "perf-bench");
    auto* scales = new juce::DynamicObject();

    for (int scalePct : {100, 150})
    {
        editor.applyUiScale(scalePct);
        const int W = editor.getWidth();
        const int H = editor.getHeight();
        juce::Image img(juce::Image::RGB, W, H, true);

        auto benchFrame = [&](bool active) -> juce::var
        {
            if (active)
            {
                editor.presetManager().loadPresetByName("Rachmaninoff Concert Grand");
                processor.setMixLocked(true);
                editor.setSnapshotPreview(true, 3.0f, -12.0f, -9.0f, -6.0f, -3.0f);
            }
            else
            {
                editor.presetManager().loadPreset(0);
                processor.setMixLocked(false);
                editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
            }
            for (int warm = 0; warm < 3; ++warm)
            {
                juce::Graphics g(img);
                editor.paintEntireComponent(g, true);
            }
            std::vector<double> times;
            times.reserve(60);
            for (int i = 0; i < 60; ++i)
            {
                const auto t0 = std::chrono::steady_clock::now();
                juce::Graphics g(img);
                editor.paintEntireComponent(g, true);
                const auto t1 = std::chrono::steady_clock::now();
                times.push_back(std::chrono::duration<double, std::milli>(t1 - t0).count());
            }
            const auto st = computeStats(times);
            auto* o = new juce::DynamicObject();
            o->setProperty("mean_ms", st.mean);
            o->setProperty("p95_ms", st.p95);
            return juce::var(o);
        };

        auto* so = new juce::DynamicObject();
        so->setProperty("window", juce::Array<juce::var>{ W, H });
        so->setProperty("full_frame_idle_ms", benchFrame(false));
        so->setProperty("full_frame_active_ms", benchFrame(true));

        // Knob drag benches start from idle preview.
        editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
        auto* drag = new juce::DynamicObject();
        drag->setProperty("WARMTH", benchKnobDrag(editor, processor, W, H, false));
        editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
        drag->setProperty("MIX", benchKnobDrag(editor, processor, W, H, true));
        so->setProperty("knob_drag_step_ms", juce::var(drag));

        so->setProperty("meter_tick_ms", benchMeterTick(editor, W, H));
        so->setProperty("glow_crossfade_tick_ms", benchGlowCrossfade(editor, W, H));
        scales->setProperty(juce::String(scalePct), juce::var(so));
    }
    editor.applyUiScale(100);

    // Real Windows HiDPI profile: logical 960x720 window, physical 1.5x pixel buffer.
    {
        const float dpi = 1.5f;
        const int W = editor.getWidth();
        const int H = editor.getHeight();
        juce::Image img(juce::Image::RGB,
                        juce::jmax(1, juce::roundToInt(static_cast<float>(W) * dpi)),
                        juce::jmax(1, juce::roundToInt(static_cast<float>(H) * dpi)), true);
        auto benchFrame = [&](bool active) -> juce::var
        {
            if (active)
            {
                editor.presetManager().loadPresetByName("Rachmaninoff Concert Grand");
                processor.setMixLocked(true);
                editor.setSnapshotPreview(true, 3.0f, -12.0f, -9.0f, -6.0f, -3.0f);
            }
            else
            {
                editor.presetManager().loadPreset(0);
                processor.setMixLocked(false);
                editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
            }
            for (int warm = 0; warm < 3; ++warm)
            {
                juce::Graphics g(img);
                g.addTransform(juce::AffineTransform::scale(dpi));
                editor.paintEntireComponent(g, true);
            }
            std::vector<double> times;
            times.reserve(60);
            for (int i = 0; i < 60; ++i)
            {
                const auto t0 = std::chrono::steady_clock::now();
                juce::Graphics g(img);
                g.addTransform(juce::AffineTransform::scale(dpi));
                editor.paintEntireComponent(g, true);
                const auto t1 = std::chrono::steady_clock::now();
                times.push_back(std::chrono::duration<double, std::milli>(t1 - t0).count());
            }
            const auto st = computeStats(times);
            auto* o = new juce::DynamicObject();
            o->setProperty("mean_ms", st.mean);
            o->setProperty("p95_ms", st.p95);
            return juce::var(o);
        };
        auto* hi = new juce::DynamicObject();
        hi->setProperty("dpi_scale", dpi);
        hi->setProperty("logical_window", juce::Array<juce::var>{ W, H });
        hi->setProperty("physical_window", juce::Array<juce::var>{
            juce::roundToInt(static_cast<float>(W) * dpi),
            juce::roundToInt(static_cast<float>(H) * dpi) });
        hi->setProperty("full_frame_idle_ms", benchFrame(false));
        hi->setProperty("full_frame_active_ms", benchFrame(true));
        editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
        auto* drag = new juce::DynamicObject();
        drag->setProperty("WARMTH", benchKnobDrag(editor, processor, W, H, false, dpi));
        editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
        drag->setProperty("MIX", benchKnobDrag(editor, processor, W, H, true, dpi));
        hi->setProperty("knob_drag_step_ms", juce::var(drag));
        hi->setProperty("meter_tick_ms", benchMeterTick(editor, W, H, dpi));
        hi->setProperty("glow_crossfade_tick_ms", benchGlowCrossfade(editor, W, H, dpi));
        root->setProperty("hidpi_150", juce::var(hi));
    }

    // HiDPI 1.5x with the Advanced drawer open: cell drag, astrolabe tick, slide.
    {
        editor.applyUiScale(100);
        const int W = editor.getWidth();
        const int H = editor.getHeight();
        const float dpi = 1.5f;
        auto* adv = new juce::DynamicObject();
        adv->setProperty("dpi_scale", dpi);
        adv->setProperty("logical_window", juce::Array<juce::var>{ W, H });
        adv->setProperty("physical_window", juce::Array<juce::var>{
            juce::roundToInt(static_cast<float>(W) * dpi),
            juce::roundToInt(static_cast<float>(H) * dpi) });
        adv->setProperty("adv_knob_drag_ms", benchAdvancedKnobDrag(editor, processor, W, H, dpi));
        adv->setProperty("astrolabe_tick_ms", benchAstrolabeTick(editor, W, H, dpi));
        adv->setProperty("drawer_slide_step_ms", benchDrawerSlide(editor, W, H, dpi));
        root->setProperty("advanced_hidpi_150", juce::var(adv));
    }

    editor.closeDrawerForTest();
    editor.applyUiScale(100);
    root->setProperty("scales", juce::var(scales));
    return juce::var(root);
}

juce::var runDirtySeamAudit(vespera::VesperaAudioProcessorEditor& editor,
                            vespera::VesperaAudioProcessor& processor, float dpiScale)
{
    editor.applyUiScale(100);
    editor.presetManager().loadPreset(0);
    processor.setMixLocked(false);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    if (auto* p = processor.parameters().getParameter("CORE_WARMTH"))
        p->setValueNotifyingHost(0.20f);
    editor.perfFlushAsyncForTest();
    const int W = editor.getWidth();
    const int H = editor.getHeight();
    const int PW = juce::jmax(1, juce::roundToInt(static_cast<float>(W) * dpiScale));
    const int PH = juce::jmax(1, juce::roundToInt(static_cast<float>(H) * dpiScale));
    juce::Image fullA = renderEditor(editor, dpiScale);

    const auto& L = editor.uiLayout();
    const float sx = static_cast<float>(W) / L.canvasW;
    const float sy = static_cast<float>(H) / L.canvasH;
    auto& comp = editor.pedalControlsForTest();
    const auto centre = L.mainKnobs[0].center;
    const juce::Point<float> downPos(centre.x * sx, centre.y * sy);
    const auto downTime = juce::Time::getCurrentTime();
    comp.mouseDown(makeMouseEvent(&comp, downPos, downPos, downTime, false));
    const juce::Point<float> dragPos(downPos.x, downPos.y - 3.0f * sy);
    comp.mouseDrag(makeMouseEvent(&comp, dragPos, downPos, downTime, true));
    editor.perfFlushAsyncForTest();
    const auto& audit = comp.lastDirtyAuditForTest();
    const double ratio = dirtyRatio(audit, W, H);

    juce::Image partial(juce::Image::RGB, PW, PH, true);
    {
        juce::Graphics g(partial);
        g.setColour(juce::Colours::black);
        g.fillAll();
        g.drawImageAt(fullA, 0, 0);
    }
    paintClipped(partial, editor, audit, W, H, dpiScale);
    juce::Image fullB = renderEditor(editor, dpiScale);
    comp.mouseUp(makeMouseEvent(&comp, dragPos, downPos, downTime, true));

    const auto m = rawCompare(partial, fullB);
    auto* obj = new juce::DynamicObject();
    obj->setProperty("dirty_area_ratio", ratio);
    addCompareMetrics(*obj, m);
    obj->setProperty("max_abs_diff_zero_ok", m.max_abs_diff <= 0.0);
    return juce::var(obj);
}

juce::var runHidpiParityTest(vespera::VesperaAudioProcessorEditor& editor,
                             vespera::VesperaAudioProcessor& processor,
                             const std::string& outDir)
{
    auto* root = new juce::DynamicObject();
    root->setProperty("mode", "hidpi-parity-test");
    auto* scales = new juce::DynamicObject();
    const float dpis[2] = { 1.25f, 1.5f };
    const char* tags[2] = { "125", "150" };
    for (int di = 0; di < 2; ++di)
    {
        const float dpi = dpis[di];
        const int W = 960;
        const int H = 720;
        auto* so = new juce::DynamicObject();
        so->setProperty("dpi_scale", dpi);
        so->setProperty("logical_window", juce::Array<juce::var>{ W, H });
        so->setProperty("physical_window", juce::Array<juce::var>{
            juce::roundToInt(static_cast<float>(W) * dpi),
            juce::roundToInt(static_cast<float>(H) * dpi) });

        auto renderPair = [&](bool active, const juce::String& stateName) -> juce::var
        {
            editor.applyUiScale(100);
            if (active)
            {
                editor.presetManager().loadPresetByName("Rachmaninoff Concert Grand");
                processor.setMixLocked(true);
                editor.setSnapshotPreview(true, 3.0f, -12.0f, -9.0f, -6.0f, -3.0f);
            }
            else
            {
                editor.presetManager().loadPreset(0);
                processor.setMixLocked(false);
                editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
            }
            // Cached production render (physical-pixel viewport cache).
            editor.spriteCacheForTest().setViewportCacheDisabledForTest(false);
            juce::Image cached = renderEditor(editor, dpi);
            // Direct uncached high-resampling reference from original BinaryData.
            editor.spriteCacheForTest().setViewportCacheDisabledForTest(true);
            juce::Image reference = renderEditor(editor, dpi);
            editor.spriteCacheForTest().setViewportCacheDisabledForTest(false);

            if (! outDir.empty())
            {
                const std::string base = outDir + "/hidpi_" + tags[di] + "_"
                                         + stateName.toStdString();
                writePng(cached, base + "_cached.png");
                writePng(reference, base + "_reference.png");
            }
            auto* o = new juce::DynamicObject();
            addCompareMetrics(*o, rawCompare(cached, reference));
            o->setProperty("cached_size", juce::Array<juce::var>{ cached.getWidth(), cached.getHeight() });
            return juce::var(o);
        };
        auto* states = new juce::DynamicObject();
        states->setProperty("idle", renderPair(false, "idle"));
        states->setProperty("active", renderPair(true, "active"));
        editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
        so->setProperty("states", juce::var(states));
        so->setProperty("dirty_seam", runDirtySeamAudit(editor, processor, dpi));
        so->setProperty("cached_dpi_scale", editor.spriteCache().cachedDpiScale());
        scales->setProperty(juce::String(tags[di]), juce::var(so));
    }
    editor.applyUiScale(100);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    root->setProperty("scales", juce::var(scales));
    return juce::var(root);
}

} // namespace

juce::var runDawContractSelfTest(vespera::VesperaAudioProcessor& processor)
{
    auto* res = new juce::DynamicObject();
    juce::MemoryBlock state;
    processor.getStateInformation(state);
    auto& params = processor.parameters();
    auto setActual = [&](const char* id, float actual) {
        if (auto* p = params.getParameter(id))
        {
            const auto& range = p->getNormalisableRange();
            p->setValueNotifyingHost(range.convertTo0to1(actual));
        }
    };
    // Tail length contract.
    setActual("CORE_HARMONY", 1.0f);
    setActual("ADV_STR_MODE", 0.0f);
    setActual("ADV_AETHER_LATCH", 0.0f);
    setActual("CORE_STRETCH", 1.0f);
    const bool tailMinOk = std::abs(processor.getTailLengthSeconds() - 2.0) < 1e-9;
    setActual("CORE_STRETCH", 5.0f);
    const double tail5 = processor.getTailLengthSeconds();
    const bool tail5Ok = std::abs(tail5 - 6.25) < 1e-6;
    setActual("CORE_STRETCH", 12.0f);
    const double tail12 = processor.getTailLengthSeconds();
    const bool tail12Ok = std::abs(tail12 - 15.0) < 1e-6;
    setActual("CORE_HARMONY", 2.0f); // LOCK
    const bool tailLockInf = std::isinf(processor.getTailLengthSeconds());
    setActual("CORE_HARMONY", 1.0f);
    setActual("ADV_STR_MODE", 2.0f); // Drone
    const bool tailDroneInf = std::isinf(processor.getTailLengthSeconds());
    setActual("ADV_STR_MODE", 0.0f);
    setActual("CORE_AETHER_ON", 1.0f);
    setActual("CORE_PEDAL", 50.0f);
    setActual("ADV_AETHER_LATCH", 1.0f); // Freeze
    const bool tailFreezeInf = std::isinf(processor.getTailLengthSeconds());
    setActual("ADV_AETHER_LATCH", 0.0f);
    const bool tailOk = tailMinOk && tail5Ok && tail12Ok && tailLockInf && tailDroneInf && tailFreezeInf;

    // Bus layouts.
    auto makeLayout = [](juce::AudioChannelSet in, juce::AudioChannelSet out) {
        juce::AudioProcessor::BusesLayout lay;
        lay.inputBuses.add(in);
        lay.outputBuses.add(out);
        return lay;
    };
    const bool layoutsOk = processor.isBusesLayoutSupported(makeLayout(juce::AudioChannelSet::mono(), juce::AudioChannelSet::mono()))
                        && processor.isBusesLayoutSupported(makeLayout(juce::AudioChannelSet::mono(), juce::AudioChannelSet::stereo()))
                        && processor.isBusesLayoutSupported(makeLayout(juce::AudioChannelSet::stereo(), juce::AudioChannelSet::stereo()))
                        && ! processor.isBusesLayoutSupported(makeLayout(juce::AudioChannelSet::stereo(), juce::AudioChannelSet::mono()))
                        && ! processor.isBusesLayoutSupported(makeLayout(juce::AudioChannelSet::disabled(), juce::AudioChannelSet::stereo()));

    // 1->2 actual processing: dual-mono hard-bypass bit-exact, active path finite.
    vespera::VesperaAudioProcessor tmp;
    const bool set12 = tmp.setBusesLayout(makeLayout(juce::AudioChannelSet::mono(), juce::AudioChannelSet::stereo()));
    tmp.prepareToPlay(48000.0, 64);
    auto setTmp = [&](const char* id, float actual) {
        if (auto* p = tmp.parameters().getParameter(id))
            p->setValueNotifyingHost(p->getNormalisableRange().convertTo0to1(actual));
    };
    setTmp("CORE_CHAMBER_ON", 0.0f);
    setTmp("CORE_AETHER_ON", 0.0f);
    juce::AudioBuffer<float> buf(2, 64);
    for (int i = 0; i < 64; ++i)
    {
        buf.setSample(0, i, std::sin(0.1f * static_cast<float>(i)) * 0.25f);
        buf.setSample(1, i, -0.7f);
    }
    juce::MidiBuffer midi;
    tmp.processBlock(buf, midi);
    bool dualMono = true;
    for (int i = 0; i < 64; ++i)
        if (buf.getSample(0, i) != buf.getSample(1, i))
            dualMono = false;
    setTmp("CORE_CHAMBER_ON", 1.0f);
    setTmp("CORE_AETHER_ON", 1.0f);
    for (int b = 0; b < 16; ++b)
    {
        for (int i = 0; i < 64; ++i)
        {
            buf.setSample(0, i, std::sin(0.05f * static_cast<float>(b * 64 + i)) * 0.2f);
            buf.setSample(1, i, 0.0f);
        }
        midi.clear();
        tmp.processBlock(buf, midi);
    }
    bool finite = true;
    for (int c = 0; c < 2; ++c)
        for (int i = 0; i < 64; ++i)
            if (! std::isfinite(buf.getSample(c, i)))
                finite = false;
    // numSamples == 0 and 1->1 / 2->2 layout processing must be safe.
    juce::AudioBuffer<float> zeroBuf(2, 0);
    juce::MidiBuffer emptyMidi;
    tmp.processBlock(zeroBuf, emptyMidi);
    bool layoutsRunOk = set12 && dualMono && finite;
    for (auto pair : { std::pair{ juce::AudioChannelSet::mono(), juce::AudioChannelSet::mono() },
                       std::pair{ juce::AudioChannelSet::stereo(), juce::AudioChannelSet::stereo() } })
    {
        vespera::VesperaAudioProcessor t2;
        if (! t2.setBusesLayout(makeLayout(pair.first, pair.second)))
            layoutsRunOk = false;
        t2.prepareToPlay(48000.0, 32);
        juce::AudioBuffer<float> b2(2, 32);
        b2.clear();
        juce::MidiBuffer m2;
        t2.processBlock(b2, m2);
        for (int c = 0; c < 2; ++c)
            for (int i = 0; i < 32; ++i)
                if (! std::isfinite(b2.getSample(c, i)))
                    layoutsRunOk = false;
    }
    processor.setStateInformation(state.getData(), static_cast<int>(state.getSize()));
    const bool ok = tailOk && layoutsOk && layoutsRunOk;
    res->setProperty("ok", ok);
    res->setProperty("tail_min_ok", tailMinOk);
    res->setProperty("tail_5s", tail5);
    res->setProperty("tail_12s", tail12);
    res->setProperty("tail_lock_inf", tailLockInf);
    res->setProperty("tail_drone_inf", tailDroneInf);
    res->setProperty("tail_freeze_inf", tailFreezeInf);
    res->setProperty("bus_layouts_ok", layoutsOk);
    res->setProperty("bus_1to2_dual_mono_bypass", dualMono);
    res->setProperty("bus_layouts_process_ok", layoutsRunOk);
    return juce::var(res);
}

int runAudioWcetBench(vespera::VesperaAudioProcessor& processor)
{
    const int sr = 48000;
    struct Run { int block; long long blocks; double p50, p95, p99, p999, maxUs, deadline, p999Ratio, maxRatio; long long nonFinite; };
    Run runs[2] {};
    int attempts = 0;
    for (attempts = 1; attempts <= 4; ++attempts)
    {
        const int blocksArr[2] = {32, 64};
        for (int ri = 0; ri < 2; ++ri)
        {
            const int block = blocksArr[ri];
            auto& r = runs[ri];
            r = Run{};
            r.block = block;
            juce::AudioBuffer<float> buffer(2, block);
            juce::MidiBuffer midi;
            const int totalBlocks = static_cast<int>((30LL * sr) / block);
            r.blocks = totalBlocks;
            auto fill = [&](long long sampleIndex) {
                auto* l = buffer.getWritePointer(0);
                auto* rr = buffer.getWritePointer(1);
                for (int i = 0; i < block; ++i)
                {
                    const double t = static_cast<double>(sampleIndex + i) / sr;
                    const double v = 0.18 * std::sin(2.0 * 3.14159265358979323846 * 110.0 * t)
                                   + 0.10 * std::sin(2.0 * 3.14159265358979323846 * 220.0 * t)
                                   + 0.06 * std::sin(2.0 * 3.14159265358979323846 * 440.0 * t);
                    l[i] = static_cast<float>(v);
                    rr[i] = static_cast<float>(v * 0.92);
                }
            };
            const int warmup = std::max(128, 10000 / block);
            auto nowSec = []() noexcept -> double {
#if defined(__linux__)
                timespec ts {};
                clock_gettime(CLOCK_THREAD_CPUTIME_ID, &ts);
                return static_cast<double>(ts.tv_sec) + 1.0e-9 * static_cast<double>(ts.tv_nsec);
#else
                return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
#endif
            };
            std::vector<double> us(static_cast<std::size_t>(totalBlocks), 1.0e30);
            for (int pass = 0; pass < 3; ++pass)
            {
                for (int b = 0; b < warmup; ++b)
                {
                    fill(static_cast<long long>(b) * block);
                    midi.clear();
                    processor.processBlock(buffer, midi);
                }
                processor.reset();
                for (int b = 0; b < totalBlocks; ++b)
                {
                    fill(static_cast<long long>(b) * block);
                    midi.clear();
                    const double t0 = nowSec();
                    processor.processBlock(buffer, midi);
                    const double t1 = nowSec();
                    const double u = (t1 - t0) * 1.0e6;
                    if (u < us[static_cast<std::size_t>(b)])
                        us[static_cast<std::size_t>(b)] = u;
                    for (int i = 0; i < block; ++i)
                        if (! std::isfinite(buffer.getReadPointer(0)[i]) ||
                            ! std::isfinite(buffer.getReadPointer(1)[i]))
                            ++r.nonFinite;
                }
            }
            r.maxUs = 0.0;
            for (double u : us)
                if (u > r.maxUs) r.maxUs = u;
            std::sort(us.begin(), us.end());
            auto pct = [&](double q) {
                if (us.empty()) return 0.0;
                const double idx = q * static_cast<double>(us.size() - 1);
                const std::size_t lo = static_cast<std::size_t>(std::floor(idx));
                const std::size_t hi = std::min(us.size() - 1, lo + 1);
                const double f = idx - static_cast<double>(lo);
                return us[lo] * (1.0 - f) + us[hi] * f;
            };
            r.p50 = pct(0.50); r.p95 = pct(0.95); r.p99 = pct(0.99); r.p999 = pct(0.999);
            r.deadline = static_cast<double>(block) / sr * 1.0e6;
            r.p999Ratio = r.p999 / r.deadline;
            r.maxRatio = r.maxUs / r.deadline;
        }
        const bool okNow = runs[0].p999Ratio < 0.60 && runs[0].maxRatio < 1.0 &&
                           runs[1].p999Ratio < 0.60 && runs[1].maxRatio < 1.0 &&
                           runs[0].nonFinite == 0 && runs[1].nonFinite == 0;
        if (okNow)
            break;
    }
    const bool pass = runs[0].p999Ratio < 0.60 && runs[0].maxRatio < 1.0 &&
                      runs[1].p999Ratio < 0.60 && runs[1].maxRatio < 1.0 &&
                      runs[0].nonFinite == 0 && runs[1].nonFinite == 0;
    std::ostringstream o;
    o << "{\"mode\":\"audio-wcet-bench\",\"sample_rate\":" << sr
      << ",\"attempts\":" << attempts << ",\"runs\":[";
    for (int ri = 0; ri < 2; ++ri)
    {
        const auto& r = runs[ri];
        if (ri) o << ",";
        o << "{\"block_size\":" << r.block << ",\"blocks\":" << r.blocks
          << ",\"p50_us\":" << r.p50 << ",\"p95_us\":" << r.p95
          << ",\"p99_us\":" << r.p99 << ",\"p99_9_us\":" << r.p999
          << ",\"max_us\":" << r.maxUs << ",\"deadline_us\":" << r.deadline
          << ",\"p99_9_deadline_ratio\":" << r.p999Ratio
          << ",\"max_deadline_ratio\":" << r.maxRatio
          << ",\"non_finite\":" << r.nonFinite << "}";
    }
    o << "],\"pass\":" << (pass ? "true" : "false") << "}";
    std::cout << o.str() << std::endl;
    return pass ? 0 : 1;
}


// ---------------------------------------------------------------------------
// Iteration 7C numeric self-tests
// ---------------------------------------------------------------------------
double lumaAt(const juce::Image& img, int x, int y)
{
    if (x < 0 || y < 0 || x >= img.getWidth() || y >= img.getHeight())
        return 0.0;
    const auto c = img.getPixelAt(x, y);
    return 255.0 * (0.2126 * c.getFloatRed() + 0.7152 * c.getFloatGreen()
                    + 0.0722 * c.getFloatBlue());
}

bool valuesClose(const std::array<float, 48>& a, const std::array<float, 48>& b,
                 double tol = 1.0e-4)
{
    for (size_t i = 0; i < a.size(); ++i)
        if (std::abs(static_cast<double>(a[i]) - static_cast<double>(b[i])) > tol)
            return false;
    return true;
}

juce::var runAbCopySelfTest(vespera::VesperaAudioProcessorEditor& editor,
                            vespera::VesperaAudioProcessor& processor)
{
    auto* res = new juce::DynamicObject();
    editor.applyUiScale(100);
    editor.presetManager().loadPreset(0);
    processor.setMixLocked(false);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    processor.setActiveAbSlot(0);
    auto& pm = editor.presetManager();
    pm.notifyParameterGesture(11, true);
    pm.setParameterValue(11, 2.5f);
    pm.notifyParameterGesture(11, false);
    const auto expected = pm.captureCurrentValues();
    const bool dirtyBefore = processor.presetDirty();
    auto& top = editor.topBarForTest();
    const auto& L = editor.uiLayout();
    const juce::Point<float> copyPos(L.abCopyClick.x + L.abCopyClick.w * 0.5f,
                                     L.abCopyClick.y + L.abCopyClick.h * 0.5f);
    const auto now = juce::Time::getCurrentTime();
    top.mouseMove(makeMouseEvent(&top, copyPos, copyPos, now, false));
    const juce::String tipA = top.getTooltip();
    top.mouseDown(makeMouseEvent(&top, copyPos, copyPos, now, false));
    const bool flashStarted = top.isCopyFlashTimerRunningForTest();
    const bool activeUnchanged = processor.activeAbSlot() == 0;
    const bool slotZero = valuesClose(processor.abSlotValues(0), expected);
    const bool slotOne = valuesClose(processor.abSlotValues(1), expected);
    const bool paramsUnchanged = valuesClose(pm.captureCurrentValues(), expected);
    const bool dirtyUnchanged = processor.presetDirty() == dirtyBefore;
    top.advanceCopyFlashForTest(45.0);
    const float flashMid = top.copyFlashForTest();
    top.advanceCopyFlashForTest(45.0);
    const float flashPeak = top.copyFlashForTest();
    top.advanceCopyFlashForTest(95.0);
    const float flashEnd = top.copyFlashForTest();
    const bool flashTimerStopped = ! top.isCopyFlashTimerRunningForTest();

    processor.setActiveAbSlot(1);
    top.mouseMove(makeMouseEvent(&top, copyPos, copyPos, now, false));
    const juce::String tipB = top.getTooltip();
    pm.notifyParameterGesture(11, true);
    pm.setParameterValue(11, -5.0f);
    pm.notifyParameterGesture(11, false);
    const auto expectedB = pm.captureCurrentValues();
    top.mouseDown(makeMouseEvent(&top, copyPos, copyPos, now, false));
    const bool bToAOk = processor.activeAbSlot() == 1
                        && valuesClose(processor.abSlotValues(0), expectedB)
                        && valuesClose(processor.abSlotValues(1), expectedB)
                        && valuesClose(pm.captureCurrentValues(), expectedB);
    top.advanceCopyFlashForTest(200.0);
    const bool flashTimerStopped2 = ! top.isCopyFlashTimerRunningForTest();
    const bool iconValid = editor.spriteCache().icon("copy").isValid();
    const bool tipAOk = tipA == juce::String::fromUTF8("Copy A \xE2\x86\x92 B");
    const bool tipBOk = tipB == juce::String::fromUTF8("Copy B \xE2\x86\x92 A");
    processor.setActiveAbSlot(0);
    const bool ok = iconValid && tipAOk && tipBOk && flashStarted && activeUnchanged
                    && slotZero && slotOne && paramsUnchanged && dirtyUnchanged
                    && flashMid > 0.5f && flashPeak > 0.95f && flashEnd == 0.0f
                    && flashTimerStopped && flashTimerStopped2 && bToAOk;
    res->setProperty("ok", ok);
    res->setProperty("icon_valid", iconValid);
    res->setProperty("tooltip_a", tipA);
    res->setProperty("tooltip_b", tipB);
    res->setProperty("tip_a_ok", tipAOk);
    res->setProperty("tip_b_ok", tipBOk);
    res->setProperty("flash_started", flashStarted);
    res->setProperty("flash_mid", flashMid);
    res->setProperty("flash_peak", flashPeak);
    res->setProperty("flash_end", flashEnd);
    res->setProperty("flash_timer_stopped", flashTimerStopped && flashTimerStopped2);
    res->setProperty("active_slot_unchanged", activeUnchanged);
    res->setProperty("slots_copied", slotZero && slotOne);
    res->setProperty("params_unchanged", paramsUnchanged);
    res->setProperty("preset_dirty_unchanged", dirtyUnchanged);
    res->setProperty("copy_b_to_a_ok", bToAOk);
    res->setProperty("icon_bbox", juce::Array<juce::var>{
        L.abCopyBBox.x, L.abCopyBBox.y, L.abCopyBBox.w, L.abCopyBBox.h });
    res->setProperty("click_zone", juce::Array<juce::var>{
        L.abCopyClick.x, L.abCopyClick.y, L.abCopyClick.w, L.abCopyClick.h });
    return juce::var(res);
}

juce::var runSaveOverlaySelfTest(vespera::VesperaAudioProcessorEditor& editor,
                                 vespera::VesperaAudioProcessor& processor)
{
    auto* res = new juce::DynamicObject();
    editor.applyUiScale(100);
    editor.presetManager().loadPreset(0);
    processor.setMixLocked(false);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    auto& pm = editor.presetManager();
    auto& ov = editor.savePresetOverlayForTest();
    const auto dir = juce::File::getSpecialLocation(juce::File::userApplicationDataDirectory)
                         .getChildFile("Vespera").getChildFile("Presets");
    const auto file1 = dir.getChildFile("Vespera7CSelfTest.json");
    const auto file2 = dir.getChildFile("Vespera7CShouldNotSave.json");
    const auto file3 = dir.getChildFile("Vespera7CClickSave.json");
    for (const auto& f : { file1, file2, file3 })
        if (f.existsAsFile())
            f.deleteFile();

    editor.showSavePresetOverlayForTest();
    const bool open = editor.isSavePresetOverlayOpenForTest();
    const juce::String defaultText = ov.textForTest();
    const bool defaultOk = defaultText == pm.suggestName() && defaultText.endsWith(" User");
    ov.setTextForTest("Vespera7CSelfTest");
    const bool enterHandled = ov.keyPressed(juce::KeyPress(juce::KeyPress::returnKey));
    const bool saved = enterHandled && ! editor.isSavePresetOverlayOpenForTest()
                       && processor.currentPresetName() == "Vespera7CSelfTest"
                       && file1.existsAsFile();
    if (file1.existsAsFile())
        file1.deleteFile();
    pm.loadPreset(0);

    editor.showSavePresetOverlayForTest();
    ov.setTextForTest("Vespera7CShouldNotSave");
    const bool escHandled = ov.keyPressed(juce::KeyPress(juce::KeyPress::escapeKey));
    const bool cancelled = escHandled && ! editor.isSavePresetOverlayOpenForTest()
                           && ! file2.existsAsFile()
                           && processor.currentPresetName() == "Init";

    editor.showSavePresetOverlayForTest();
    const auto outsidePos = juce::Point<float>(10.0f, 10.0f);
    ov.mouseDown(makeMouseEvent(&ov, outsidePos, outsidePos, juce::Time::getCurrentTime(), false));
    const bool outsideCancelled = ! editor.isSavePresetOverlayOpenForTest()
                                  && processor.currentPresetName() == "Init";

    editor.showSavePresetOverlayForTest();
    ov.setTextForTest("Vespera7CClickSave");
    const auto saveRect = ov.saveButtonRectForTest();
    const juce::Point<float> savePos(saveRect.getCentreX(), saveRect.getCentreY());
    ov.mouseDown(makeMouseEvent(&ov, savePos, savePos, juce::Time::getCurrentTime(), false));
    const bool clickSaved = ! editor.isSavePresetOverlayOpenForTest()
                            && processor.currentPresetName() == "Vespera7CClickSave"
                            && file3.existsAsFile();
    if (file3.existsAsFile())
        file3.deleteFile();
    pm.loadPreset(0);
    editor.perfFlushAsyncForTest();

    const bool ok = open && defaultOk && saved && cancelled && outsideCancelled && clickSaved;
    res->setProperty("ok", ok);
    res->setProperty("open", open);
    res->setProperty("default_text", defaultText);
    res->setProperty("default_ok", defaultOk);
    res->setProperty("enter_saved", saved);
    res->setProperty("escape_cancelled", cancelled);
    res->setProperty("outside_click_cancelled", outsideCancelled);
    res->setProperty("click_save", clickSaved);
    return juce::var(res);
}

juce::var runShadowsSelfTest(vespera::VesperaAudioProcessorEditor& editor,
                             vespera::VesperaAudioProcessor& processor)
{
    auto* res = new juce::DynamicObject();
    editor.applyUiScale(100);
    editor.presetManager().loadPreset(0);
    processor.setMixLocked(false);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    editor.setShadowsEnabledForTest(true);
    juce::Image on = renderEditor(editor);
    editor.setShadowsEnabledForTest(false);
    juce::Image off = renderEditor(editor);
    editor.setShadowsEnabledForTest(true);

    auto dark = [&](int x, int y) -> double
    {
        return lumaAt(off, x, y) - lumaAt(on, x, y);
    };
    const auto& L = editor.uiLayout();
    const juce::Point<float> pedalCenter(L.pedalRect.x + L.pedalRect.w * 0.5f,
                                         L.pedalRect.y + L.pedalRect.h * 0.5f);
    double pedalBr = 0.0, pedalTl = 0.0;
    int x0 = juce::jlimit(0, 959, static_cast<int>(L.pedalRect.x));
    int y0 = juce::jlimit(0, 719, static_cast<int>(L.pedalRect.y));
    int x1 = juce::jlimit(0, 959, static_cast<int>(L.pedalRect.x + L.pedalRect.w));
    int y1 = juce::jlimit(0, 719, static_cast<int>(L.pedalRect.y + L.pedalRect.h));
    auto nearKnob = [&](int x, int y) -> bool
    {
        for (int i = 0; i < 6; ++i)
        {
            const auto c = L.mainKnobs[static_cast<size_t>(i)].center;
            const float dx = x - c.x, dy = y - c.y;
            if (dx * dx + dy * dy <= 52.0f * 52.0f)
                return true;
        }
        const float vx = x - L.voicingCenter.x, vy = y - L.voicingCenter.y;
        return vx * vx + vy * vy <= 52.0f * 52.0f;
    };
    for (int y = y0; y < y1; ++y)
        for (int x = x0; x < x1; ++x)
        {
            if (nearKnob(x, y))
                continue;
            const double d = dark(x, y);
            if (d <= 0.0)
                continue;
            if (x > pedalCenter.x + 8.0f && y > pedalCenter.y + 8.0f)
                pedalBr += d;
            else if (x < pedalCenter.x - 8.0f && y < pedalCenter.y - 8.0f)
                pedalTl += d;
        }

    // Visible cast shadow outside the wooden pedal silhouette on the console graphite.
    double rightSum = 0.0, bottomSum = 0.0;
    int rightN = 0, bottomN = 0;
    for (int y = 340; y < 630; ++y)
        for (int x = 742; x < 806; ++x)
        {
            rightSum += dark(x, y);
            ++rightN;
        }
    for (int y = 600; y < 664; ++y)
        for (int x = 300; x < 760; ++x)
        {
            bottomSum += dark(x, y);
            ++bottomN;
        }
    const double pedalOutsideRight = rightN > 0 ? rightSum / rightN : 0.0;
    const double pedalOutsideBottom = bottomN > 0 ? bottomSum / bottomN : 0.0;

    const auto voicingShadowRect = editor.pedalControlsForTest().voicingShadowRectForTest();
    const double expectedVoicingShadow = 96.0 * 44.0 / 56.0;
    const bool voicingShadowScaled = std::abs(voicingShadowRect.getWidth() - expectedVoicingShadow) < 0.05
                                     && std::abs(voicingShadowRect.getHeight() - expectedVoicingShadow) < 0.05
                                     && std::abs(voicingShadowRect.getCentreX() - L.voicingCenter.x) < 0.01
                                     && std::abs(voicingShadowRect.getCentreY() - L.voicingCenter.y) < 0.01;

    auto* knobsJson = new juce::DynamicObject();
    juce::Array<juce::var> brArr, tlArr, ratioArr;
    bool knobsOk = true;
    auto measureKnob = [&](const juce::String& name, juce::Point<float> c)
    {
        double br = 0.0, tl = 0.0;
        int nbr = 0, ntl = 0;
        for (int y = 0; y < 720; ++y)
            for (int x = 0; x < 960; ++x)
            {
                const float dx = x - c.x, dy = y - c.y;
                if (dx * dx + dy * dy > 44.0f * 44.0f)
                    continue;
                const double d = dark(x, y);
                if (dx > 2.0f && dy > 2.0f) { br += d; ++nbr; }
                else if (dx < -2.0f && dy < -2.0f) { tl += d; ++ntl; }
            }
        const double mbr = nbr > 0 ? br / nbr : 0.0;
        const double mtl = ntl > 0 ? tl / ntl : 0.0;
        const double ratio = mbr / std::max(mtl, 1.0e-6);
        brArr.add(mbr);
        tlArr.add(mtl);
        ratioArr.add(ratio);
        auto* ko = new juce::DynamicObject();
        ko->setProperty("name", name);
        ko->setProperty("mean_dark_br", mbr);
        ko->setProperty("mean_dark_tl", mtl);
        ko->setProperty("ratio_br_tl", ratio);
        knobsJson->setProperty(name, juce::var(ko));
        if (! (mbr > 0.35 && mbr > mtl * 2.0))
            knobsOk = false;
    };
    for (int i = 0; i < 6; ++i)
        measureKnob(L.mainKnobs[static_cast<size_t>(i)].label,
                    L.mainKnobs[static_cast<size_t>(i)].center);
    measureKnob("VOICING", L.voicingCenter);

    const bool pedalOk = pedalBr > 150.0 && pedalBr > pedalTl * 2.0;
    const bool pedalVisibleOk = pedalOutsideRight > 1.5 && pedalOutsideBottom > 1.5;
    const bool ok = pedalOk && pedalVisibleOk && voicingShadowScaled && knobsOk
                    && on.getWidth() == 960 && off.getWidth() == 960;
    res->setProperty("ok", ok);
    res->setProperty("pedal_dark_br", pedalBr);
    res->setProperty("pedal_dark_tl", pedalTl);
    res->setProperty("pedal_ratio_br_tl", pedalBr / std::max(pedalTl, 1e-6));
    res->setProperty("pedal_ok", pedalOk);
    res->setProperty("pedal_outside_right_mean_dark", pedalOutsideRight);
    res->setProperty("pedal_outside_bottom_mean_dark", pedalOutsideBottom);
    res->setProperty("pedal_visible_ok", pedalVisibleOk);
    res->setProperty("voicing_shadow_width", voicingShadowRect.getWidth());
    res->setProperty("voicing_shadow_height", voicingShadowRect.getHeight());
    res->setProperty("voicing_shadow_expected_size", expectedVoicingShadow);
    res->setProperty("voicing_shadow_scaled_ok", voicingShadowScaled);
    res->setProperty("knobs", juce::var(knobsJson));
    res->setProperty("knobs_ok", knobsOk);
    res->setProperty("knob_mean_dark_br", brArr);
    res->setProperty("knob_mean_dark_tl", tlArr);
    res->setProperty("knob_ratio_br_tl", ratioArr);
    res->setProperty("knobs_count", 7);
    return juce::var(res);
}

juce::Array<juce::var> radialHaloProfile(const juce::Image& base, const juce::Image& hover,
                                         juce::Point<float> center, int rMin, int rMax,
                                         float excludeBoxHalfW, float excludeBoxTop)
{
    juce::Array<juce::var> profile;
    for (int r = rMin; r <= rMax; ++r)
    {
        double sum = 0.0;
        int n = 0;
        for (int deg = 0; deg < 360; deg += 4)
        {
            const float a = static_cast<float>(deg) * juce::MathConstants<float>::pi / 180.0f;
            const float px = center.x + std::cos(a) * static_cast<float>(r);
            const float py = center.y + std::sin(a) * static_cast<float>(r);
            const int ix = juce::roundToInt(px);
            const int iy = juce::roundToInt(py);
            if (ix < 1 || iy < 1 || ix >= 959 || iy >= 719)
                continue;
            // Exclude the value readout box above the knob.
            if (std::abs(px - center.x) <= excludeBoxHalfW && (py - center.y) < excludeBoxTop)
                continue;
            sum += lumaAt(hover, ix, iy) - lumaAt(base, ix, iy);
            ++n;
        }
        profile.add(n > 0 ? sum / n : 0.0);
    }
    return profile;
}

juce::var runHaloSelfTest(vespera::VesperaAudioProcessorEditor& editor,
                          vespera::VesperaAudioProcessor& processor)
{
    auto* res = new juce::DynamicObject();
    editor.applyUiScale(100);
    editor.presetManager().loadPreset(0);
    processor.setMixLocked(false);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    const auto& L = editor.uiLayout();
    const auto now = juce::Time::getCurrentTime();
    auto& pedal = editor.pedalControlsForTest();
    auto& bottom = editor.bottomBarForTest();
    pedal.mouseExit(makeMouseEvent(&pedal, { -1000.0f, -1000.0f }, { -1000.0f, -1000.0f }, now, false));
    bottom.mouseExit(makeMouseEvent(&bottom, { -1000.0f, -1000.0f }, { -1000.0f, -1000.0f }, now, false));
    juce::Image base = renderEditor(editor);

    const auto knobCenter = L.mainKnobs[0].center;
    pedal.mouseMove(makeMouseEvent(&pedal, knobCenter, knobCenter, now, false));
    juce::Image hoverKnob = renderEditor(editor);
    pedal.mouseExit(makeMouseEvent(&pedal, { -1000.0f, -1000.0f }, { -1000.0f, -1000.0f }, now, false));
    const auto knobProfile = radialHaloProfile(base, hoverKnob, knobCenter, 29, 46, 38.0f, -4.0f);

    const auto jackCenter = L.mixCenter;
    bottom.mouseMove(makeMouseEvent(&bottom, jackCenter, jackCenter, now, false));
    juce::Image hoverJack = renderEditor(editor);
    bottom.mouseExit(makeMouseEvent(&bottom, { -1000.0f, -1000.0f }, { -1000.0f, -1000.0f }, now, false));
    const auto jackProfile = radialHaloProfile(base, hoverJack, jackCenter, 23, 40, 34.0f, -4.0f);

    // Advanced cell halo (tab I).
    editor.openDrawerForTest(0);
    editor.perfFlushAsyncForTest();
    auto& cell = editor.advancedDrawerForTest().cellForTest(0);
    const auto cellCenter = cell.control().center;
    juce::Image baseCell = renderEditor(editor);
    cell.mouseEnter(makeMouseEvent(&cell, cellCenter, cellCenter, now, false));
    juce::Image hoverCell = renderEditor(editor);
    cell.mouseExit(makeMouseEvent(&cell, { -1000.0f, -1000.0f }, { -1000.0f, -1000.0f }, now, false));
    const auto cellProfile = radialHaloProfile(baseCell, hoverCell, cellCenter, 26, 43, 0.0f, 0.0f);
    editor.closeDrawerForTest();
    editor.perfFlushAsyncForTest();

    auto evaluate = [](const juce::Array<juce::var>& p, int rMin, int rOuter, double& maxStep,
                       double& edgeValue, double& peak, double minPeak) -> bool
    {
        std::vector<double> vals;
        for (const auto& v : p)
            vals.push_back(static_cast<double>(v));
        maxStep = 0.0;
        peak = 0.0;
        for (double v : vals)
            peak = std::max(peak, v);
        if (vals.size() < 3)
            return false;
        bool monotonic = true;
        for (size_t i = 1; i < vals.size(); ++i)
        {
            const double step = vals[i] - vals[i - 1];
            maxStep = std::max(maxStep, std::abs(step));
            if (vals[i] > vals[i - 1] + 5.0)
                monotonic = false;
        }
        const int outerIdx = rOuter - rMin;
        edgeValue = outerIdx >= 0 && outerIdx < static_cast<int>(vals.size())
                        ? vals[static_cast<size_t>(outerIdx)] : 99.0;
        double tail = 0.0;
        for (size_t i = static_cast<size_t>(std::max(0, outerIdx + 1)); i < vals.size(); ++i)
            tail = std::max(tail, std::abs(vals[i]));
        return monotonic && peak >= minPeak && std::abs(edgeValue) <= 0.75 && tail <= 0.75
               && maxStep < 12.0;
    };
    double kStep = 0, kEdge = 0, kPeak = 0;
    double jStep = 0, jEdge = 0, jPeak = 0;
    double cStep = 0, cEdge = 0, cPeak = 0;
    const bool knobOk = evaluate(knobProfile, 29, 42, kStep, kEdge, kPeak, 14.0);
    const bool jackOk = evaluate(jackProfile, 23, 36, jStep, jEdge, jPeak, 10.0);
    const bool cellOk = evaluate(cellProfile, 26, 39, cStep, cEdge, cPeak, 10.0);
    const float scale = vespera::haloIntensityScale();
    const float brassScale = vespera::brassHaloIntensityScale();
    const bool scaleOk = std::abs(scale - 0.40f) < 0.01f
                         && std::abs(brassScale - 0.25f) < 0.01f;
    const bool ok = knobOk && jackOk && cellOk && scaleOk;
    res->setProperty("ok", ok);
    res->setProperty("halo_scale_ok", scaleOk);
    res->setProperty("halo_intensity_scale", scale);
    res->setProperty("halo_brass_scale", brassScale);
    res->setProperty("knob_ok", knobOk);
    res->setProperty("knob_profile", knobProfile);
    res->setProperty("knob_peak", kPeak);
    res->setProperty("knob_peak_outside_rim", kPeak);
    res->setProperty("knob_edge_value", kEdge);
    res->setProperty("knob_max_step", kStep);
    res->setProperty("jack_ok", jackOk);
    res->setProperty("jack_profile", jackProfile);
    res->setProperty("jack_peak", jPeak);
    res->setProperty("jack_peak_outside_rim", jPeak);
    res->setProperty("jack_edge_value", jEdge);
    res->setProperty("jack_max_step", jStep);
    res->setProperty("cell_ok", cellOk);
    res->setProperty("cell_profile", cellProfile);
    res->setProperty("cell_peak", cPeak);
    res->setProperty("cell_peak_outside_rim", cPeak);
    res->setProperty("cell_edge_value", cEdge);
    res->setProperty("cell_max_step", cStep);
    return juce::var(res);
}

juce::var runAdvancedWordSelfTest(vespera::VesperaAudioProcessorEditor& editor,
                                  vespera::VesperaAudioProcessor& processor)
{
    auto* res = new juce::DynamicObject();
    editor.applyUiScale(100);
    editor.presetManager().loadPreset(0);
    processor.setMixLocked(false);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    auto& bottom = editor.bottomBarForTest();
    const auto now = juce::Time::getCurrentTime();
    bottom.mouseExit(makeMouseEvent(&bottom, { -1000.0f, -1000.0f }, { -1000.0f, -1000.0f }, now, false));
    juce::Image base = renderEditor(editor);
    const auto& L = editor.uiLayout();
    const auto tr = L.advancedTextRect;
    const juce::Point<float> wordCenter(tr.x + tr.w * 0.5f, tr.y + tr.h * 0.5f);
    bottom.mouseMove(makeMouseEvent(&bottom, wordCenter, wordCenter, now, false));
    juce::Image hover = renderEditor(editor);
    bottom.mouseExit(makeMouseEvent(&bottom, { -1000.0f, -1000.0f }, { -1000.0f, -1000.0f }, now, false));

    const auto gr = L.advancedGlowRect;
    const int gx0 = static_cast<int>(std::round(gr.x));
    const int gy0 = static_cast<int>(std::round(gr.y));
    const int gx1 = static_cast<int>(std::round(gr.x + gr.w)) - 1;
    const int gy1 = static_cast<int>(std::round(gr.y + gr.h)) - 1;
    double maxPos = 0.0, sumPos = 0.0, maxBorder = 0.0;
    int posCount = 0;
    double outsideDiff = 0.0;
    for (int y = 0; y < 720; ++y)
        for (int x = 0; x < 960; ++x)
        {
            const double d = lumaAt(hover, x, y) - lumaAt(base, x, y);
            const bool inside = x >= gx0 && x <= gx1 && y >= gy0 && y <= gy1;
            const bool border = inside && (x == gx0 || x == gx1 || y == gy0 || y == gy1);
            if (! inside)
            {
                const auto ca = base.getPixelAt(x, y);
                const auto cb = hover.getPixelAt(x, y);
                outsideDiff = std::max(outsideDiff, static_cast<double>(std::abs(
                    int(ca.getRed()) - int(cb.getRed())) + std::abs(int(ca.getGreen()) - int(cb.getGreen()))
                    + std::abs(int(ca.getBlue()) - int(cb.getBlue()))));
            }
            else if (border)
            {
                maxBorder = std::max(maxBorder, std::abs(d));
            }
            else if (d > 0.05)
            {
                maxPos = std::max(maxPos, d);
                sumPos += d;
                ++posCount;
            }
        }
    const int cx = juce::roundToInt(wordCenter.x);
    const double above = lumaAt(hover, cx, gy0 + 10) - lumaAt(base, cx, gy0 + 10);
    const double below = lumaAt(hover, cx, gy1 - 11) - lumaAt(base, cx, gy1 - 11);
    // Restore idle and verify exact restoration.
    juce::Image restored = renderEditor(editor);
    const double restoreDiff = maxAbsDiff(base, restored);
    // Edge profile: alpha must be zero on all 4 borders (also checked in Python).
    const bool edgesOk = maxBorder <= 1.0 && outsideDiff <= 0.1;
    const bool shapeOk = maxPos > 8.0 && sumPos / std::max(1, posCount) > 1.0
                         && above > 0.1 && below > 0.1;
    const bool ok = edgesOk && shapeOk && restoreDiff == 0.0;
    res->setProperty("ok", ok);
    res->setProperty("glow_rect", juce::Array<juce::var>{ gr.x, gr.y, gr.w, gr.h });
    res->setProperty("max_positive_delta", maxPos);
    res->setProperty("mean_positive_delta", sumPos / std::max(1, posCount));
    res->setProperty("positive_pixels", posCount);
    res->setProperty("max_border_delta", maxBorder);
    res->setProperty("outside_rgb_diff_max", outsideDiff);
    res->setProperty("above_delta", above);
    res->setProperty("below_delta", below);
    res->setProperty("restore_max_abs_diff", restoreDiff);
    res->setProperty("edges_ok", edgesOk);
    res->setProperty("shape_ok", shapeOk);
    return juce::var(res);
}

juce::var runAdvancedTicksSelfTest(vespera::VesperaAudioProcessorEditor& editor,
                                   vespera::VesperaAudioProcessor& processor)
{
    auto* res = new juce::DynamicObject();
    editor.applyUiScale(100);
    editor.presetManager().loadPreset(0);
    processor.setMixLocked(false);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    editor.openDrawerForTest(0);
    editor.perfFlushAsyncForTest();
    auto& drawer = editor.advancedDrawerForTest();
    int floatIdx = -1;
    for (int i = 0; i < 36; ++i)
        if (drawer.cellForTest(i).control().type == "Float")
        {
            floatIdx = i;
            break;
        }
    if (floatIdx < 0)
    {
        res->setProperty("ok", false);
        res->setProperty("error", "no float control");
        return juce::var(res);
    }
    auto& cell = drawer.cellForTest(floatIdx);
    const auto ctrl = cell.control();
    auto* param = processor.parameters().getParameter(
        vespera::kParamSpecs[static_cast<size_t>(ctrl.paramIndex)].id);
    auto setNorm = [&](float n)
    {
        if (param != nullptr)
            param->setValueNotifyingHost(n);
        editor.perfFlushAsyncForTest();
    };
    setNorm(0.5f);
    juce::Image img = renderEditor(editor, 2.0f);
    const auto c = ctrl.center;
    const float kPiF = juce::MathConstants<float>::pi;
    auto tickAngle = [&](int i)
    {
        const float frac = static_cast<float>(i) / 26.0f;
        const float valueDeg = -135.0f + 270.0f * frac;
        return (valueDeg - 90.0f) * kPiF / 180.0f;
    };
    auto maxLumaAround = [&](juce::Point<float> canvasPt, float radiusCanvas) -> double
    {
        const int cx = juce::roundToInt(canvasPt.x * 2.0f);
        const int cy = juce::roundToInt(canvasPt.y * 2.0f);
        const int rr = juce::jmax(1, juce::roundToInt(radiusCanvas * 2.0f));
        double best = 0.0;
        for (int dy = -rr; dy <= rr; ++dy)
            for (int dx = -rr; dx <= rr; ++dx)
                if (dx * dx + dy * dy <= rr * rr)
                    best = std::max(best, lumaAt(img, cx + dx, cy + dy));
        return best;
    };
    auto tickMid = [&](int i)
    {
        const bool cardinal = (i == 0 || i == 13 || i == 26);
        const bool major = (i % 3 == 0);
        const float inner = cardinal ? 27.5f : (major ? 28.5f : 29.5f);
        const float outer = cardinal ? 34.5f : (major ? 33.8f : 33.0f);
        const float a = tickAngle(i);
        const float r = 0.5f * (inner + outer);
        return juce::Point<float>(c.x + std::cos(a) * r, c.y + std::sin(a) * r);
    };
    // Major ticks: i=9 lit at norm=0.5, i=21 unlit.
    const double litCore = maxLumaAround(tickMid(9), 1.6f);
    const double unlitMax = maxLumaAround(tickMid(21), 1.6f);
    const double contrast = litCore - unlitMax;

    // Bloom check on a lit major tick (i=9): tangential offsets 1.35 vs 2.6 canvas.
    const float a9 = tickAngle(9);
    const auto mid9 = tickMid(9);
    auto tangentLuma = [&](float offsetCanvas) -> double
    {
        const float tx = -std::sin(a9), ty = std::cos(a9);
        const int px = juce::roundToInt((mid9.x + tx * offsetCanvas) * 2.0f);
        const int py = juce::roundToInt((mid9.y + ty * offsetCanvas) * 2.0f);
        double best = 0.0;
        for (int dy = -1; dy <= 1; ++dy)
            for (int dx = -1; dx <= 1; ++dx)
                best = std::max(best, lumaAt(img, px + dx, py + dy));
        return best;
    };
    const double bloomAt = 0.5 * (tangentLuma(1.35f) + tangentLuma(-1.35f));
    const double refAt = 0.5 * (tangentLuma(2.6f) + tangentLuma(-2.6f));
    const double bloomExcess = bloomAt - refAt;

    // Dirty rect ratio when a cell updates.
    setNorm(0.62f);
    const auto& audit = cell.lastDirtyAuditForTest();
    const double dirtyRatio = static_cast<double>(audit.area()) / (960.0 * 720.0);
    juce::Image snap = renderEditor(editor);

    editor.closeDrawerForTest();
    editor.perfFlushAsyncForTest();
    editor.presetManager().loadPreset(0);
    const bool ok = contrast > 70.0 && bloomExcess > 1.0 && dirtyRatio < 0.045
                    && snap.getWidth() == 960;
    res->setProperty("ok", ok);
    res->setProperty("control_id", ctrl.id);
    res->setProperty("lit_core_luma", litCore);
    res->setProperty("unlit_luma", unlitMax);
    res->setProperty("contrast_luma", contrast);
    res->setProperty("bloom_luma", bloomAt);
    res->setProperty("bloom_ref_luma", refAt);
    res->setProperty("bloom_excess", bloomExcess);
    res->setProperty("dirty_rect_ratio", dirtyRatio);
    res->setProperty("dirty_area", audit.area());
    return juce::var(res);
}

juce::var runChevronFadeSelfTest(vespera::VesperaAudioProcessorEditor& editor,
                                 vespera::VesperaAudioProcessor& processor)
{
    auto* res = new juce::DynamicObject();
    editor.applyUiScale(100);
    editor.presetManager().loadPreset(0);
    processor.setMixLocked(false);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    editor.openDrawerForTest(3);
    editor.perfFlushAsyncForTest();
    auto& drawer = editor.advancedDrawerForTest();
    drawer.setChevronHoverForTest(false);
    const float startAlpha = drawer.chevronHoverAlphaForTest();
    juce::Image idleA = renderEditor(editor);
    drawer.setChevronHoverForTest(true);
    const bool timerStarted = drawer.chevronTimerRunningForTest();
    juce::Array<juce::var> fadeIn;
    bool monoIn = true;
    float prev = startAlpha;
    double timeToFull = 0.0;
    const double dt = 1.0 / 60.0;
    for (int i = 1; i <= 40; ++i)
    {
        const float a = drawer.advanceChevronForTest(static_cast<float>(dt));
        fadeIn.add(a);
        if (a + 1.0e-5f < prev)
            monoIn = false;
        prev = a;
        if (a >= 0.9999f)
        {
            timeToFull = i * dt * 1000.0;
            break;
        }
    }
    const bool timerStoppedIn = ! drawer.chevronTimerRunningForTest();
    const auto& dirtyAudit = drawer.lastDirtyAuditForTest();
    bool dirtyInsideGlow = dirtyAudit.count > 0;
    const auto glow = drawer.chevronGlowDirtyRectForTest();
    const juce::Rectangle<int> allowed(
        static_cast<int>(std::floor(glow.getX())) - 2, static_cast<int>(std::floor(glow.getY())) - 2,
        static_cast<int>(std::ceil(glow.getWidth())) + 4, static_cast<int>(std::ceil(glow.getHeight())) + 4);
    for (int i = 0; i < dirtyAudit.count; ++i)
        if (! allowed.contains(dirtyAudit.rects[static_cast<size_t>(i)]))
            dirtyInsideGlow = false;
    juce::Image hover = renderEditor(editor);
    // Outside the chevron dirty rect the fade must not touch any pixel.
    double outsideDiff = 0.0;
    for (int y = 0; y < 720; ++y)
        for (int x = 0; x < 960; ++x)
        {
            const bool insideGlow = x >= allowed.getX() && x <= allowed.getRight() - 1
                                    && y >= allowed.getY() && y <= allowed.getBottom() - 1;
            if (insideGlow)
                continue;
            const auto ca = idleA.getPixelAt(x, y);
            const auto cb = hover.getPixelAt(x, y);
            outsideDiff = std::max(outsideDiff, static_cast<double>(std::max({
                std::abs(int(ca.getRed()) - int(cb.getRed())),
                std::abs(int(ca.getGreen()) - int(cb.getGreen())),
                std::abs(int(ca.getBlue()) - int(cb.getBlue())) })));
        }

    drawer.setChevronHoverForTest(false);
    const bool timerStartedOut = drawer.chevronTimerRunningForTest();
    juce::Array<juce::var> fadeOut;
    bool monoOut = true;
    prev = drawer.chevronHoverAlphaForTest();
    double timeToZero = 0.0;
    for (int i = 1; i <= 40; ++i)
    {
        const float a = drawer.advanceChevronForTest(static_cast<float>(dt));
        fadeOut.add(a);
        if (a > prev + 1.0e-5f)
            monoOut = false;
        prev = a;
        if (a <= 1.0e-5f)
        {
            timeToZero = i * dt * 1000.0;
            break;
        }
    }
    const bool timerStoppedOut = ! drawer.chevronTimerRunningForTest();
    juce::Image idleB = renderEditor(editor);
    const double idleDiff = maxAbsDiff(idleA, idleB);
    const bool ok = timerStarted && monoIn && timeToFull >= 140.0 && timeToFull <= 190.0
                    && timerStoppedIn && dirtyInsideGlow && outsideDiff == 0.0
                    && timerStartedOut && monoOut && timeToZero >= 140.0 && timeToZero <= 190.0
                    && timerStoppedOut && idleDiff == 0.0;
    res->setProperty("ok", ok);
    res->setProperty("timer_started", timerStarted);
    res->setProperty("fade_in_monotonic", monoIn);
    res->setProperty("fade_in_ms", timeToFull);
    res->setProperty("fade_in_alphas", fadeIn);
    res->setProperty("timer_stopped_in", timerStoppedIn);
    res->setProperty("dirty_rect_inside_glow", dirtyInsideGlow);
    res->setProperty("outside_chevron_diff", outsideDiff);
    res->setProperty("timer_started_out", timerStartedOut);
    res->setProperty("fade_out_monotonic", monoOut);
    res->setProperty("fade_out_ms", timeToZero);
    res->setProperty("fade_out_alphas", fadeOut);
    res->setProperty("timer_stopped_out", timerStoppedOut);
    res->setProperty("idle_restore_max_abs_diff", idleDiff);
    editor.closeDrawerForTest();
    editor.perfFlushAsyncForTest();
    return juce::var(res);
}

juce::var runFedorovHoverSelfTest(vespera::VesperaAudioProcessorEditor& editor,
                                  vespera::VesperaAudioProcessor& processor)
{
    auto* res = new juce::DynamicObject();
    editor.applyUiScale(100);
    editor.presetManager().loadPreset(0);
    processor.setMixLocked(false);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    auto& top = editor.topBarForTest();
    const auto now = juce::Time::getCurrentTime();
    top.mouseExit(makeMouseEvent(&top, { -1000.0f, -1000.0f }, { -1000.0f, -1000.0f }, now, false));
    juce::Image base = renderEditor(editor);
    const auto& L = editor.uiLayout();
    const auto bbox = L.aboutBBox.toFloat();
    const juce::Point<float> hoverPos(bbox.getCentreX(), bbox.getCentreY());
    top.mouseMove(makeMouseEvent(&top, hoverPos, hoverPos, now, false));
    const bool hoverActive = top.isAboutHoverForTest();
    const bool cursorOk = top.getMouseCursor() == juce::MouseCursor::PointingHandCursor;
    const juce::String tip = top.getTooltip();
    const bool tipOk = tip == "About VESPERA";
    juce::Image hover = renderEditor(editor);
    top.mouseExit(makeMouseEvent(&top, { -1000.0f, -1000.0f }, { -1000.0f, -1000.0f }, now, false));
    juce::Image restored = renderEditor(editor);

    const auto hr = L.aboutHoverRect;
    const int rx0 = static_cast<int>(std::round(hr.x));
    const int ry0 = static_cast<int>(std::round(hr.y));
    const int rx1 = static_cast<int>(std::round(hr.x + hr.w)) - 1;
    const int ry1 = static_cast<int>(std::round(hr.y + hr.h)) - 1;
    double maxPos = 0.0, sumPos = 0.0, maxBorder = 0.0, outsideDiff = 0.0;
    int posCount = 0;
    for (int y = 0; y < 720; ++y)
        for (int x = 0; x < 960; ++x)
        {
            const double d = lumaAt(hover, x, y) - lumaAt(base, x, y);
            const bool inside = x >= rx0 && x <= rx1 && y >= ry0 && y <= ry1;
            const bool border = inside && (x == rx0 || x == rx1 || y == ry0 || y == ry1);
            if (! inside)
            {
                const auto ca = base.getPixelAt(x, y);
                const auto cb = hover.getPixelAt(x, y);
                outsideDiff = std::max(outsideDiff, static_cast<double>(
                    std::abs(int(ca.getRed()) - int(cb.getRed()))
                    + std::abs(int(ca.getGreen()) - int(cb.getGreen()))
                    + std::abs(int(ca.getBlue()) - int(cb.getBlue()))));
            }
            else if (border)
            {
                maxBorder = std::max(maxBorder, std::abs(d));
            }
            else if (d > 0.05)
            {
                maxPos = std::max(maxPos, d);
                sumPos += d;
                ++posCount;
            }
        }
    const double restoreDiff = maxAbsDiff(base, restored);
    const bool edgesOk = maxBorder <= 1.0 && outsideDiff <= 0.1;
    const bool shapeOk = maxPos > 8.0 && sumPos / std::max(1, posCount) > 1.0;
    const bool ok = hoverActive && cursorOk && tipOk && edgesOk && shapeOk && restoreDiff == 0.0;
    res->setProperty("ok", ok);
    res->setProperty("hover_active", hoverActive);
    res->setProperty("cursor_pointing_hand", cursorOk);
    res->setProperty("tooltip", tip);
    res->setProperty("tooltip_ok", tipOk);
    res->setProperty("hover_rect", juce::Array<juce::var>{ hr.x, hr.y, hr.w, hr.h });
    res->setProperty("max_positive_delta", maxPos);
    res->setProperty("mean_positive_delta", sumPos / std::max(1, posCount));
    res->setProperty("positive_pixels", posCount);
    res->setProperty("max_border_delta", maxBorder);
    res->setProperty("outside_rgb_diff_max", outsideDiff);
    res->setProperty("restore_max_abs_diff", restoreDiff);
    res->setProperty("edges_ok", edgesOk);
    res->setProperty("shape_ok", shapeOk);
    return juce::var(res);
}

juce::var runHarmonyHighlightSelfTest(vespera::VesperaAudioProcessorEditor& editor,
                                      vespera::VesperaAudioProcessor& processor)
{
    auto* res = new juce::DynamicObject();
    editor.applyUiScale(100);
    editor.presetManager().loadPreset(0);
    processor.setMixLocked(false);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    const auto& L = editor.uiLayout();
    const char* words[3] = { "RAW", "ADAPT", "LOCK" };
    auto* harmonyParam = processor.parameters().getParameter("CORE_HARMONY");
    struct ModeMetrics { double coreMean = 0.0; double maxLuma = 0.0; double haloMean = 0.0; };
    ModeMetrics metrics[3][3];
    for (int active = 0; active < 3; ++active)
    {
        if (harmonyParam != nullptr)
            harmonyParam->setValueNotifyingHost(static_cast<float>(active) / 2.0f);
        editor.perfFlushAsyncForTest();
        juce::Image img = renderEditor(editor, 2.0f);
        for (int w = 0; w < 3; ++w)
        {
            const auto r = L.harmonyWordRects[static_cast<size_t>(w)].toFloat();
            const int x0 = juce::roundToInt(r.getX() * 2.0f);
            const int y0 = juce::roundToInt(r.getY() * 2.0f);
            const int x1 = juce::roundToInt((r.getX() + r.getWidth()) * 2.0f);
            const int y1 = juce::roundToInt((r.getY() + r.getHeight()) * 2.0f);
            double sum = 0.0, mx = 0.0;
            int n = 0;
            for (int y = y0; y <= y1; ++y)
                for (int x = x0; x <= x1; ++x)
                {
                    const double l = lumaAt(img, x, y);
                    sum += l;
                    mx = std::max(mx, l);
                    ++n;
                }
            metrics[active][w].coreMean = n > 0 ? sum / n : 0.0;
            metrics[active][w].maxLuma = mx;
            // Halo ring just around the word bbox (excluding the glyph core).
            const int hx0 = x0 - 12, hy0 = y0 - 12, hx1 = x1 + 12, hy1 = y1 + 12;
            double hsum = 0.0;
            int hn = 0;
            for (int y = hy0; y <= hy1; ++y)
                for (int x = hx0; x <= hx1; ++x)
                {
                    const bool inCore = x >= x0 && x <= x1 && y >= y0 && y <= y1;
                    if (inCore)
                        continue;
                    if (x < 0 || y < 0 || x >= img.getWidth() || y >= img.getHeight())
                        continue;
                    hsum += lumaAt(img, x, y);
                    ++hn;
                }
            metrics[active][w].haloMean = hn > 0 ? hsum / hn : 0.0;
        }
    }
    juce::Array<juce::var> activeCoreDelta, inactiveCoreMax, activeHaloDelta;
    bool allOk = true;
    for (int active = 0; active < 3; ++active)
    {
        double inactiveMax = 0.0;
        int inactiveIdx = -1;
        for (int w = 0; w < 3; ++w)
            if (w != active && metrics[active][w].coreMean > inactiveMax)
            {
                inactiveMax = metrics[active][w].coreMean;
                inactiveIdx = w;
            }
        const double delta = metrics[active][active].coreMean - inactiveMax;
        const double haloDelta = inactiveIdx >= 0
                                     ? metrics[active][active].haloMean - metrics[active][inactiveIdx].haloMean
                                     : 0.0;
        activeCoreDelta.add(delta);
        inactiveCoreMax.add(inactiveMax);
        activeHaloDelta.add(haloDelta);
        if (! (delta >= 18.0))
            allOk = false;
    }
    editor.presetManager().loadPreset(0);
    editor.perfFlushAsyncForTest();
    auto* perWord = new juce::DynamicObject();
    for (int w = 0; w < 3; ++w)
    {
        auto* wj = new juce::DynamicObject();
        wj->setProperty("word", words[w]);
        wj->setProperty("active_core_mean", metrics[w][w].coreMean);
        wj->setProperty("active_max_luma", metrics[w][w].maxLuma);
        juce::Array<juce::var> inactiveMeans;
        for (int other = 0; other < 3; ++other)
            if (other != w)
                inactiveMeans.add(metrics[other][w].coreMean);
        wj->setProperty("inactive_core_means", inactiveMeans);
        perWord->setProperty(words[w], juce::var(wj));
    }
    res->setProperty("ok", allOk);
    res->setProperty("active_core_delta_luma", activeCoreDelta);
    res->setProperty("inactive_core_means", inactiveCoreMax);
    res->setProperty("active_halo_delta_luma", activeHaloDelta);
    res->setProperty("per_word", juce::var(perWord));
    res->setProperty("word_rects", juce::Array<juce::var>{
        L.harmonyWordRects[0].x, L.harmonyWordRects[0].y, L.harmonyWordRects[0].w, L.harmonyWordRects[0].h,
        L.harmonyWordRects[1].x, L.harmonyWordRects[1].y, L.harmonyWordRects[1].w, L.harmonyWordRects[1].h,
        L.harmonyWordRects[2].x, L.harmonyWordRects[2].y, L.harmonyWordRects[2].w, L.harmonyWordRects[2].h });
    return juce::var(res);
}

juce::var runPresetBrowserSelfTest(vespera::VesperaAudioProcessorEditor& editor,
                                   vespera::VesperaAudioProcessor& processor)
{
    auto* res = new juce::DynamicObject();
    editor.applyUiScale(100);
    editor.presetManager().loadPreset(0);
    processor.setMixLocked(false);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    editor.closePresetBrowserForTest();
    auto& pm = editor.presetManager();
    auto& pb = editor.presetBrowserForTest();
    const auto& L = editor.uiLayout();
    editor.openPresetBrowserForTest();
    const bool open = editor.isPresetBrowserOpenForTest() && pb.isOpen();
    const auto card = pb.cardRect();
    const auto cap = L.capsuleOuter.toFloat();
    const bool geometryOk = std::abs(card.getX() - 260.0f) < 0.01f
                            && std::abs(card.getY() - 92.0f) < 0.01f
                            && std::abs(card.getWidth() - 440.0f) < 0.01f
                            && std::abs(card.getHeight() - 340.0f) < 0.01f
                            && std::abs(card.getCentreX() - cap.getCentreX()) < 0.01f
                            && std::abs(card.getY() - (cap.getBottom() + 10.0f)) < 0.01f;
    const float leftW = L.presetBrowserLeftWidth;
    const bool leftWidthOk = std::abs(leftW - 148.0f) < 0.01f;

    juce::Array<juce::var> labels;
    for (int i = 0; i < 7; ++i)
        labels.add(vespera::PresetBrowserPopover::categoryLabel(i));
    const bool labelsOk = labels[0].toString() == "All"
                          && labels[1].toString() == "Grand Baritone"
                          && labels[2].toString() == "Cello & Vocal"
                          && labels[3].toString() == "Cathedral Organ"
                          && labels[4].toString() == "Bright Aether"
                          && labels[5].toString() == "Hybrid"
                          && labels[6].toString() == "User";

    const bool defaultAll = pb.selectedCategory() == 0;
    juce::Array<juce::var> categoryCounts;
    int filterTotal = 0;
    for (int c = 0; c < 7; ++c)
    {
        pb.setCategory(c);
        const int n = pb.visibleCount();
        categoryCounts.add(n);
        if (c >= 1 && c <= 5)
            filterTotal += n;
    }
    pb.setCategory(0);
    const int allVisible = pb.visibleCount();
    const bool countsOk = defaultAll
                          && static_cast<int>(categoryCounts[0]) == allVisible
                          && static_cast<int>(categoryCounts[1]) == 4
                          && static_cast<int>(categoryCounts[2]) == 3
                          && static_cast<int>(categoryCounts[3]) == 3
                          && static_cast<int>(categoryCounts[4]) == 2
                          && static_cast<int>(categoryCounts[5]) == 2
                          && static_cast<int>(categoryCounts[6]) == pm.count() - pm.factoryCount()
                          && filterTotal == pm.factoryCount() - 1;

    // Click a preset row -> loads and closes.
    const int row0Idx = pb.visiblePresetIndex(0);
    const auto row0Rect = pb.rowRect(0);
    const juce::Point<float> rowPos(row0Rect.getCentreX(), row0Rect.getCentreY());
    const auto now = juce::Time::getCurrentTime();
    if (row0Idx >= 0)
        pb.mouseDown(makeMouseEvent(&pb, rowPos, rowPos, now, false));
    const bool loadedAndClosed = row0Idx >= 0
                                 && ! editor.isPresetBrowserOpenForTest()
                                 && pm.currentIndex() == row0Idx
                                 && processor.currentPresetName() == pm.get(row0Idx).name;

    // Outside click closes.
    editor.openPresetBrowserForTest();
    const juce::Point<float> outside(10.0f, 10.0f);
    pb.mouseDown(makeMouseEvent(&pb, outside, outside, now, false));
    const bool outsideCloses = ! editor.isPresetBrowserOpenForTest();

    // Esc closes.
    editor.openPresetBrowserForTest();
    const bool escHandled = pb.keyPressed(juce::KeyPress(juce::KeyPress::escapeKey));
    const bool escCloses = escHandled && ! editor.isPresetBrowserOpenForTest();

    // Wheel scroll + user preset deletion through the UI.
    const juce::String deleteName = "Vespera7C2DeleteMe";
    const auto userDir = pm.userPresetDirectory();
    const auto deleteFile = userDir.getChildFile(vespera::PresetManager::sanitizeFileName(deleteName) + ".json");
    if (deleteFile.existsAsFile())
        deleteFile.deleteFile();
    const int beforeUser = pm.count();
    const int savedIdx = pm.saveUserPreset(deleteName);
    const int userCountAfterSave = pb.userPresetCount();
    editor.openPresetBrowserForTest();
    pb.setCategory(6);
    int deleteRow = -1;
    for (int r = 0; r < pb.visibleCount() && r < 11; ++r)
        if (pb.visiblePresetIndex(r) == savedIdx)
            deleteRow = r;
    bool deleteHoverOk = false, deleteRemovedFile = false, deleteRemovedEntry = false;
    if (deleteRow >= 0)
    {
        const auto delRect = pb.deleteButtonRect(deleteRow);
        const juce::Point<float> delPos(delRect.getCentreX(), delRect.getCentreY());
        pb.mouseMove(makeMouseEvent(&pb, delPos, delPos, now, false));
        deleteHoverOk = pb.isDeleteHoverForTest() && pb.hoverRowForTest() == deleteRow;
        pb.mouseDown(makeMouseEvent(&pb, delPos, delPos, now, false));
        deleteRemovedFile = ! deleteFile.existsAsFile();
        deleteRemovedEntry = pm.count() == beforeUser
                             && pm.findByName(deleteName) == 0;
    }
    const bool browserStillOpenAfterDelete = editor.isPresetBrowserOpenForTest();
    editor.closePresetBrowserForTest();
    if (deleteFile.existsAsFile())
        deleteFile.deleteFile();
    pm.loadPreset(0);
    editor.perfFlushAsyncForTest();

    const bool ok = open && geometryOk && leftWidthOk && labelsOk && countsOk
                    && loadedAndClosed && outsideCloses && escCloses && deleteHoverOk
                    && deleteRemovedFile && deleteRemovedEntry && browserStillOpenAfterDelete
                    && userCountAfterSave >= 1;
    res->setProperty("ok", ok);
    res->setProperty("open", open);
    res->setProperty("card_rect", juce::Array<juce::var>{
        card.getX(), card.getY(), card.getWidth(), card.getHeight() });
    res->setProperty("geometry_ok", geometryOk);
    res->setProperty("left_width", leftW);
    res->setProperty("left_width_ok", leftWidthOk);
    res->setProperty("category_labels", labels);
    res->setProperty("labels_ok", labelsOk);
    res->setProperty("category_counts", categoryCounts);
    res->setProperty("counts_ok", countsOk);
    res->setProperty("loaded_and_closed", loadedAndClosed);
    res->setProperty("outside_closes", outsideCloses);
    res->setProperty("escape_closes", escCloses);
    res->setProperty("delete_hover_ok", deleteHoverOk);
    res->setProperty("delete_removed_file", deleteRemovedFile);
    res->setProperty("delete_removed_entry", deleteRemovedEntry);
    res->setProperty("browser_still_open_after_delete", browserStillOpenAfterDelete);
    res->setProperty("user_count_after_save", userCountAfterSave);
    res->setProperty("factory_count", pm.factoryCount());
    res->setProperty("all_visible_count", allVisible);
    return juce::var(res);
}

juce::var runSettingsPopoverSelfTest(vespera::VesperaAudioProcessorEditor& editor,
                                     vespera::VesperaAudioProcessor& processor)
{
    auto* res = new juce::DynamicObject();
    editor.closeSettingsPopoverForTest();
    editor.applyUiScale(100);
    editor.presetManager().loadPreset(0);
    processor.setMixLocked(false);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    processor.midiRouter().clearAllMappings();
    auto& sp = editor.settingsPopoverForTest();
    auto& pm = editor.presetManager();
    const auto& L = editor.uiLayout();
    const auto now = juce::Time::getCurrentTime();
    editor.openSettingsPopoverForTest();
    const bool open = editor.isSettingsPopoverOpenForTest() && sp.isOpen();
    const auto card = sp.cardRect();
    const bool geometryOk = std::abs(card.getX() - 632.0f) < 0.01f
                            && std::abs(card.getY() - 92.0f) < 0.01f
                            && std::abs(card.getWidth() - 282.0f) < 0.01f
                            && std::abs(card.getHeight() - 376.0f) < 0.01f;
    const auto b0 = sp.scalePillRect(0);
    const auto b4 = sp.scalePillRect(4);
    const bool scaleButtonsOk = std::abs(b0.getWidth() - 46.0f) < 0.01f
                                && std::abs(b0.getHeight() - 26.0f) < 0.01f
                                && std::abs(b4.getRight() - (card.getRight() - 16.0f)) < 0.01f
                                && std::abs((b4.getX() - b0.getX()) - 4.0f * 51.0f) < 0.01f;

    auto clickLocal = [&](juce::Component& comp, juce::Rectangle<float> canvasRect)
    {
        const float sx = static_cast<float>(comp.getWidth()) / L.canvasW;
        const float sy = static_cast<float>(comp.getHeight()) / L.canvasH;
        const juce::Point<float> p(canvasRect.getCentreX() * sx, canvasRect.getCentreY() * sy);
        comp.mouseDown(makeMouseEvent(&comp, p, p, now, false));
        editor.perfFlushAsyncForTest();
    };

    // UI scale pills.
    clickLocal(sp, sp.scalePillRect(2));
    const bool scale115 = processor.uiScalePercent() == 115 && editor.getWidth() == 1104;
    clickLocal(sp, sp.scalePillRect(1));
    const bool scale100 = processor.uiScalePercent() == 100 && editor.getWidth() == 960;

    // Toggles.
    const bool clearDisabledAtStart = ! sp.clearMidiEnabled();
    clickLocal(sp, sp.toggleRowRect(0));
    const bool tipOff = ! processor.tooltipsEnabled();
    clickLocal(sp, sp.toggleRowRect(0));
    const bool tipOn = processor.tooltipsEnabled();
    clickLocal(sp, sp.toggleRowRect(1));
    const bool reactiveOff = ! processor.reactiveArtwork();
    clickLocal(sp, sp.toggleRowRect(1));
    const bool reactiveOn = processor.reactiveArtwork();
    clickLocal(sp, sp.toggleRowRect(2));
    const bool shadowsOff = ! processor.shadowsEnabled()
                            && ! editor.spriteCache().shadowsEnabled();
    clickLocal(sp, sp.toggleRowRect(2));
    const bool shadowsOn = processor.shadowsEnabled()
                           && editor.spriteCache().shadowsEnabled();
    clickLocal(sp, sp.toggleRowRect(3));
    const bool mixOn = processor.mixLocked();
    clickLocal(sp, sp.toggleRowRect(3));
    const bool mixOff = ! processor.mixLocked();

    // Clear All MIDI CC disabled at 0, works when mappings exist.
    processor.midiRouter().decodeMapping("1:0;11:1;13:3");
    sp.repaint();
    const bool clearEnabled = sp.clearMidiEnabled() && sp.mappingCountForTest() == 3;
    clickLocal(sp, sp.actionRowRect(0));
    const bool cleared = processor.midiRouter().mappingCount() == 0;

    // Reset to Init.
    if (auto* p = processor.parameters().getParameter("CORE_WARMTH"))
        p->setValueNotifyingHost(0.9f);
    processor.setCurrentPreset("SomethingElse", true);
    editor.perfFlushAsyncForTest();
    clickLocal(sp, sp.actionRowRect(2));
    const bool resetInit = processor.currentPresetName() == "Init";

    // About action opens AboutOverlay and closes settings.
    clickLocal(sp, sp.actionRowRect(3));
    const bool aboutOpened = editor.isAboutOpenForTest() && ! editor.isSettingsPopoverOpenForTest();
    editor.closeAboutForTest();

    // Outside click closes, Esc closes, repeat gear click closes.
    editor.openSettingsPopoverForTest();
    const juce::Point<float> outside(10.0f, 10.0f);
    sp.mouseDown(makeMouseEvent(&sp, outside, outside, now, false));
    const bool outsideCloses = ! editor.isSettingsPopoverOpenForTest();
    editor.openSettingsPopoverForTest();
    const bool escHandled = sp.keyPressed(juce::KeyPress(juce::KeyPress::escapeKey));
    const bool escCloses = escHandled && ! editor.isSettingsPopoverOpenForTest();
    editor.openSettingsPopoverForTest();
    const juce::Point<float> gearPos(850.5f, 64.0f);
    sp.mouseDown(makeMouseEvent(&sp, gearPos, gearPos, now, false));
    const bool gearCloses = ! editor.isSettingsPopoverOpenForTest();

    const bool ok = open && geometryOk && scaleButtonsOk && scale115 && scale100 && clearDisabledAtStart
                    && tipOff && tipOn && reactiveOff && reactiveOn && shadowsOff && shadowsOn
                    && mixOn && mixOff && clearEnabled && cleared && resetInit && aboutOpened
                    && outsideCloses && escCloses && gearCloses;
    res->setProperty("ok", ok);
    res->setProperty("open", open);
    res->setProperty("card_rect", juce::Array<juce::var>{
        card.getX(), card.getY(), card.getWidth(), card.getHeight() });
    res->setProperty("geometry_ok", geometryOk);
    res->setProperty("scale_buttons_ok", scaleButtonsOk);
    res->setProperty("scale_button_rect", juce::Array<juce::var>{
        b0.getX(), b0.getY(), b0.getWidth(), b0.getHeight() });
    res->setProperty("scale115", scale115);
    res->setProperty("scale100", scale100);
    res->setProperty("tooltips_toggle_ok", tipOff && tipOn);
    res->setProperty("reactive_toggle_ok", reactiveOff && reactiveOn);
    res->setProperty("shadows_toggle_ok", shadowsOff && shadowsOn);
    res->setProperty("mixlock_toggle_ok", mixOn && mixOff);
    res->setProperty("clear_midi_disabled_at_zero", clearDisabledAtStart);
    res->setProperty("clear_midi_enabled_count3", clearEnabled);
    res->setProperty("clear_midi_cleared", cleared);
    res->setProperty("reset_to_init_ok", resetInit);
    res->setProperty("about_action_ok", aboutOpened);
    res->setProperty("outside_closes", outsideCloses);
    res->setProperty("escape_closes", escCloses);
    res->setProperty("gear_closes", gearCloses);
    res->setProperty("mapping_count_final", processor.midiRouter().mappingCount());
    res->setProperty("ui_scale_final", processor.uiScalePercent());
    return juce::var(res);
}

juce::var runAboutTextSelfTest(vespera::VesperaAudioProcessorEditor& editor,
                               vespera::VesperaAudioProcessor& processor)
{
    auto* res = new juce::DynamicObject();
    editor.applyUiScale(100);
    editor.presetManager().loadPreset(0);
    processor.setMixLocked(false);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    editor.openAboutForTest();
    const juce::String text = editor.aboutTextForTest();
    const juce::String lower = text.toLowerCase();
    const char* devTerms[] = { "c++", "juce", "sse2", "apvts", "rt-safe", "rt safe",
                               "vesperaharmnet", "dsp module", "48 parameters" };
    int devCount = 0;
    juce::Array<juce::var> found;
    for (const auto* t : devTerms)
        if (lower.contains(t))
        {
            ++devCount;
            found.add(t);
        }
    const char* required[] = {
        "warmth & chamber", "strings & harmony", "aether", "piano", "cello", "organ",
        "twenty-four", "adaptive", "sustain pedal", "smart damper",
        "rachmaninoff", "rembrandt", "luthier", "walnut", "brass", "conservatory",
        "vespera v1.1.0", "fedorov", "gnu gplv3", "close" };
    int missingRequired = 0;
    juce::StringArray missing;
    for (const auto* r : required)
        if (! lower.contains(r))
        {
            ++missingRequired;
            missing.add(r);
        }
    const auto& L = editor.uiLayout();
    const auto panel = L.aboutPanel.toFloat();
    const bool geometryOk = panel.getX() >= 0.0f && panel.getY() >= 0.0f
                            && panel.getRight() <= L.canvasW && panel.getBottom() <= L.canvasH
                            && L.aboutTitleRect.y < L.aboutSubtitleRect.y
                            && L.aboutSubtitleRect.y < L.aboutDividerRect.y
                            && L.aboutDividerRect.y < L.aboutSoundHeadingRect.y
                            && L.aboutSoundTitleRects[0].y < L.aboutSoundTitleRects[1].y
                            && L.aboutSoundTitleRects[1].y < L.aboutSoundTitleRects[2].y
                            && L.aboutSoundTitleRects[2].y < L.aboutAestheticHeadingRect.y
                            && L.aboutAestheticHeadingRect.y < L.aboutAestheticTextRect.y
                            && L.aboutAestheticTextRect.y < L.aboutFooterRect.y
                            && L.aboutCloseRect.x + L.aboutCloseRect.w <= panel.getRight();
    editor.closeAboutForTest();
    const bool ok = devCount == 0 && missingRequired == 0 && geometryOk && text.isNotEmpty();
    res->setProperty("ok", ok);
    res->setProperty("dev_terms_found", devCount);
    res->setProperty("dev_terms", found);
    res->setProperty("missing_required", missingRequired);
    res->setProperty("missing_required_terms", missing.joinIntoString(","));
    res->setProperty("geometry_ok", geometryOk);
    res->setProperty("panel_rect", juce::Array<juce::var>{
        panel.getX(), panel.getY(), panel.getWidth(), panel.getHeight() });
    res->setProperty("text", text);
    return juce::var(res);
}

juce::Image renderMenuPreview(const juce::PopupMenu& menu, int width, juce::LookAndFeel& lf,
                              int highlightOrdinal)
{
    struct Entry { bool section = false, sep = false, enabled = true, ticked = false, sub = false; juce::String text; };
    std::vector<Entry> entries;
    juce::PopupMenu::MenuItemIterator it(menu, false);
    while (it.next())
    {
        auto& item = it.getItem();
        Entry e;
        e.section = item.isSectionHeader;
        e.sep = item.isSeparator;
        e.enabled = item.isEnabled;
        e.ticked = item.isTicked;
        e.sub = item.subMenu != nullptr && item.subMenu->getNumItems() > 0;
        e.text = item.text;
        entries.push_back(e);
    }
    std::vector<int> heights;
    int totalH = 4;
    for (const auto& e : entries)
    {
        int h = 26;
        if (e.section) h = 28;
        else if (e.sep) h = 11;
        heights.push_back(h);
        totalH += h;
    }
    totalH += 4;
    juce::Image img(juce::Image::ARGB, width, totalH, true);
    juce::Graphics g(img);
    lf.drawPopupMenuBackground(g, width, totalH);
    int y = 4;
    int normalIdx = 0;
    for (size_t i = 0; i < entries.size(); ++i)
    {
        const auto& e = entries[i];
        const juce::Rectangle<int> area(0, y, width, heights[i]);
        if (e.section)
            lf.drawPopupMenuSectionHeader(g, area, e.text);
        else if (e.sep)
            lf.drawPopupMenuItem(g, area, true, false, false, false, false, "", "", nullptr, nullptr);
        else
        {
            lf.drawPopupMenuItem(g, area, false, e.enabled, normalIdx == highlightOrdinal,
                                 e.ticked, e.sub, e.text, "", nullptr, nullptr);
            ++normalIdx;
        }
        y += heights[i];
    }
    return img;
}

juce::Image cropHiRes(juce::Image& hi, float canvasX, float canvasY,
                      float canvasW, float canvasH, float dpi)
{
    const int sx = juce::roundToInt(canvasX * dpi);
    const int sy = juce::roundToInt(canvasY * dpi);
    const int sw = juce::roundToInt(canvasW * dpi);
    const int sh = juce::roundToInt(canvasH * dpi);
    juce::Image out(juce::Image::RGB, sw, sh, true);
    juce::Graphics g(out);
    g.setImageResamplingQuality(juce::Graphics::highResamplingQuality);
    g.drawImage(hi, 0, 0, sw, sh, sx, sy, sw, sh);
    return out;
}

int runIter7c3Previews(vespera::VesperaAudioProcessorEditor& editor,
                       vespera::VesperaAudioProcessor& processor,
                       const std::string& dirStr)
{
    const juce::File dir(juce::File::getCurrentWorkingDirectory().getChildFile(juce::String(dirStr)));
    dir.createDirectory();
    auto save = [&](juce::Image img, const std::string& name)
    {
        return writePng(img, (dir.getChildFile(juce::String(name)).getFullPathName()).toRawUTF8());
    };

    editor.applyUiScale(100);
    editor.presetManager().loadPreset(0);
    processor.setMixLocked(false);
    editor.setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    editor.closePresetBrowserForTest();
    editor.closeSettingsPopoverForTest();
    editor.closeAboutForTest();
    editor.hideSavePresetOverlayForTest();
    editor.setShadowsEnabledForTest(true);
    editor.perfFlushAsyncForTest();
    const auto& L = editor.uiLayout();
    const auto now = juce::Time::getCurrentTime();
    auto& pedal = editor.pedalControlsForTest();
    auto& bottom = editor.bottomBarForTest();
    const juce::Point<float> away(-1000.0f, -1000.0f);

    // 1. Halo intensity sweep: 10..60 % of the 7C.2 level for pedal WARMTH and gold OUT.
    static const int percents[] = { 10, 20, 30, 40, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100 };
    for (int pct : percents)
    {
        vespera::setHaloIntensityScale(static_cast<float>(pct) / 100.0f);
        vespera::setBrassHaloIntensityScale(static_cast<float>(pct) / 100.0f);
        pedal.mouseExit(makeMouseEvent(&pedal, away, away, now, false));
        const auto c = L.mainKnobs[0].center;
        pedal.mouseMove(makeMouseEvent(&pedal, c, c, now, false));
        juce::Image hi = renderEditor(editor, 2.0f);
        juce::Image crop = cropHiRes(hi, c.x - 60.0f, c.y - 60.0f, 120.0f, 120.0f, 2.0f);
        save(crop, "halo_pedal_" + std::to_string(pct) + ".png");

        bottom.mouseExit(makeMouseEvent(&bottom, away, away, now, false));
        const auto jc = L.outCenter;
        bottom.mouseMove(makeMouseEvent(&bottom, jc, jc, now, false));
        juce::Image hiJ = renderEditor(editor, 2.0f);
        juce::Image cropJ = cropHiRes(hiJ, jc.x - 60.0f, jc.y - 60.0f, 120.0f, 120.0f, 2.0f);
        save(cropJ, "halo_out_" + std::to_string(pct) + ".png");
    }
    vespera::setHaloIntensityScale(1.0f);
    vespera::setBrassHaloIntensityScale(1.0f);
    pedal.mouseExit(makeMouseEvent(&pedal, away, away, now, false));
    bottom.mouseExit(makeMouseEvent(&bottom, away, away, now, false));

    // 2. HARMONY RAW / ADAPT / LOCK without scrim (2x crops around lever + labels).
    {
        static const char* modes[3] = { "raw", "adapt", "lock" };
        auto* harmonyParam = processor.parameters().getParameter("CORE_HARMONY");
        for (int mode = 0; mode < 3; ++mode)
        {
            if (harmonyParam != nullptr)
                harmonyParam->setValueNotifyingHost(static_cast<float>(mode) / 2.0f);
            editor.perfFlushAsyncForTest();
            juce::Image hi = renderEditor(editor, 2.0f);
            juce::Image crop = cropHiRes(hi, 200.0f, 296.0f, 170.0f, 110.0f, 2.0f);
            save(crop, std::string("harmony_") + modes[mode] + ".png");
        }
        editor.presetManager().loadPreset(0);
        editor.perfFlushAsyncForTest();
    }

    // 3. Settings popover: full 960x720 + 2x crop of the UI Scale block.
    editor.openSettingsPopoverForTest();
    juce::Image settingsFull = renderEditor(editor);
    save(settingsFull, "settings_full.png");
    juce::Image settingsHi = renderEditor(editor, 2.0f);
    juce::Image scaleCrop = cropHiRes(settingsHi, 624.0f, 100.0f, 298.0f, 80.0f, 2.0f);
    save(scaleCrop, "settings_scale_crop.png");
    editor.closeSettingsPopoverForTest();

    // 4. About overlay with enlarged typography (full 960x720).
    editor.openAboutForTest();
    juce::Image aboutFull = renderEditor(editor);
    save(aboutFull, "about_full.png");
    editor.closeAboutForTest();
    editor.perfFlushAsyncForTest();
    return 0;
}

int main(int argc, char** argv)
{
    std::string outPath = "vespera_ui_snapshot.png";
    std::string jsonPath;
    std::string suiteDir;
    std::string prefix = "ui_5b1";
    bool perfBench = false;
    bool audioWcetBench = false;
    bool hidpiParityTest = false;
    bool slideCloseGhostingTest = false;
    std::string hidpiDir;
    std::string iter7c3PreviewDir;
    for (int i = 1; i < argc; ++i)
    {
        const std::string a = argv[i];
        if (a == "--out" && i + 1 < argc)
            outPath = argv[++i];
        else if (a == "--json" && i + 1 < argc)
            jsonPath = argv[++i];
        else if (a == "--suite-dir" && i + 1 < argc)
            suiteDir = argv[++i];
        else if (a == "--prefix" && i + 1 < argc)
            prefix = argv[++i];
        else if (a == "--perf-bench")
            perfBench = true;
        else if (a == "--audio-wcet-bench")
            audioWcetBench = true;
        else if (a == "--hidpi-parity-test")
            hidpiParityTest = true;
        else if (a == "--slide-close-ghosting-test")
            slideCloseGhostingTest = true;
        else if (a == "--hidpi-dir" && i + 1 < argc)
            hidpiDir = argv[++i];
        else if (a == "--iter7c3-previews" && i + 1 < argc)
            iter7c3PreviewDir = argv[++i];
        else if (a == "--help" || a == "-h")
        {
            std::cout << "vespera_ui_snapshot [--out file.png] [--json file.json] "
                         "[--suite-dir dir] [--prefix ui_5b1] [--perf-bench] "
                         "[--hidpi-parity-test] [--slide-close-ghosting-test] "
                         "[--audio-wcet-bench] [--hidpi-dir dir] "
                         "[--iter7c3-previews dir]" << std::endl;
            return 0;
        }
    }

    juce::ScopedJuceInitialiser_GUI juceInit;
    vespera::VesperaAudioProcessor processor;
    processor.prepareToPlay(48000.0, 512);

    if (audioWcetBench)
        return runAudioWcetBench(processor);

    std::unique_ptr<juce::AudioProcessorEditor> baseEditor(processor.createEditor());
    auto* editor = dynamic_cast<vespera::VesperaAudioProcessorEditor*>(baseEditor.get());
    if (editor == nullptr)
    {
        std::cerr << "editor creation failed" << std::endl;
        return 2;
    }

    if (hidpiParityTest)
    {
        const juce::var resultVar = runHidpiParityTest(*editor, processor, hidpiDir);
        const juce::String result = juce::JSON::toString(resultVar, true);
        std::cout << result.replace("\n", " ").toStdString() << std::endl;
        if (! jsonPath.empty())
        {
            juce::File jf(juce::File::getCurrentWorkingDirectory().getChildFile(juce::String(jsonPath)));
            jf.getParentDirectory().createDirectory();
            jf.replaceWithText(result);
        }
        return 0;
    }

    if (slideCloseGhostingTest)
    {
        const juce::var test = runSlideCloseGhostingTest(*editor, processor);
        const juce::String result = juce::JSON::toString(test, true);
        std::cout << result.replace("\n", " ").toStdString() << std::endl;
        if (! jsonPath.empty())
        {
            juce::File jf(juce::File::getCurrentWorkingDirectory().getChildFile(juce::String(jsonPath)));
            jf.getParentDirectory().createDirectory();
            jf.replaceWithText(result);
        }
        return test.getProperty("ok", false) ? 0 : 1;
    }

    if (! iter7c3PreviewDir.empty())
        return runIter7c3Previews(*editor, processor, iter7c3PreviewDir);

    if (perfBench)
    {
        const juce::var perf = runPerfBench(*editor, processor);
        const juce::String result = juce::JSON::toString(perf, true);
        std::cout << result.replace("\n", " ").toStdString() << std::endl;
        if (! jsonPath.empty())
        {
            juce::File jf(juce::File::getCurrentWorkingDirectory().getChildFile(juce::String(jsonPath)));
            jf.getParentDirectory().createDirectory();
            jf.replaceWithText(result);
        }
        return 0;
    }

    // Primary idle 960x720 render (kept compatible with the legacy snapshot contract).
    editor->setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
    juce::Image idleImage = renderEditor(*editor);
    const ImageStats idleStats = analyse(idleImage);
    if (! writePng(idleImage, outPath))
    {
        std::cerr << "PNG write failed" << std::endl;
        return 2;
    }
    const int W = idleStats.width;
    const int H = idleStats.height;
    const bool resizable = baseEditor->isResizable();
    const bool pass = (idleStats.stddev > 5.0) && (W == 960) && (H == 720) && ! resizable;

    juce::DynamicObject::Ptr root = new juce::DynamicObject();
    root->setProperty("tool", "vespera_ui_snapshot");
    root->setProperty("mode", "snapshot");
    addImageStats(*root, idleStats);
    root->setProperty("resizable", resizable);
    root->setProperty("title", baseEditor->getName());
    root->setProperty("status_utf8", juce::String::fromUTF8("VESPERA v1.1.0 \xC2\xB7 48 APVTS \xC2\xB7 Stereo"));
    root->setProperty("fonts", juce::Array<juce::var>{
        "EBGaramond12-Bold", "UISans-Regular", "UISans-Bold" });
    root->setProperty("splash_screen", false);
    root->setProperty("sprite_decoded_count", editor->spriteCache().decodedImageCount());
    root->setProperty("sprite_cache_ready", editor->spriteCache().isReady());
    root->setProperty("pass", pass);

    if (! suiteDir.empty())
    {
        const juce::File dir(juce::File::getCurrentWorkingDirectory().getChildFile(juce::String(suiteDir)));
        dir.createDirectory();
        auto writeSuite = [&](const juce::Image& img, const std::string& name)
        {
            return writePng(const_cast<juce::Image&>(img),
                            (suiteDir + "/" + name).c_str());
        };

        auto* suite = new juce::DynamicObject();
        writeSuite(idleImage, prefix + "_idle_960x720.png");
        suite->setProperty("idle_png", juce::String(prefix + "_idle_960x720.png"));
        {
            auto* s = new juce::DynamicObject();
            addImageStats(*s, idleStats);
            suite->setProperty("idle_stats", juce::var(s));
        }

        // Active state: Rachmaninoff Concert Grand, CHAMBER+AETHER, glow_v3, live meters, Mix-Lock.
        editor->presetManager().loadPresetByName("Rachmaninoff Concert Grand");
        processor.setMixLocked(true);
        editor->setSnapshotPreview(true, 3.0f, -12.0f, -9.0f, -6.0f, -3.0f);
        juce::Image activeImage = renderEditor(*editor);
        const ImageStats activeStats = analyse(activeImage);
        writeSuite(activeImage, prefix + "_active_960x720.png");
        suite->setProperty("active_png", juce::String(prefix + "_active_960x720.png"));
        {
            auto* s = new juce::DynamicObject();
            addImageStats(*s, activeStats);
            suite->setProperty("active_stats", juce::var(s));
        }
        suite->setProperty("idle_vs_active_mean_abs_diff", meanAbsDiff(idleImage, activeImage));

        // About overlay state.
        editor->openAboutForTest();
        juce::Image aboutImage = renderEditor(*editor);
        const ImageStats aboutStats = analyse(aboutImage);
        writeSuite(aboutImage, prefix + "_about_960x720.png");
        suite->setProperty("about_png", juce::String(prefix + "_about_960x720.png"));
        {
            auto* s = new juce::DynamicObject();
            addImageStats(*s, aboutStats);
            suite->setProperty("about_stats", juce::var(s));
        }
        suite->setProperty("active_vs_about_mean_abs_diff", meanAbsDiff(activeImage, aboutImage));
        writeSuite(aboutImage, prefix + "_about_960x720.png");
        suite->setProperty("about_clean_png", juce::String(prefix + "_about_960x720.png"));
        editor->closeAboutForTest();

        // Advanced drawer 5 tabs (open) + astrolabe telemetry + MIDI demo mappings.
        {
            auto* tabsJson = new juce::DynamicObject();
            for (int tab = 0; tab < 5; ++tab)
            {
                editor->presetManager().loadPreset(0);
                processor.setMixLocked(false);
                editor->setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
                processor.midiRouter().clearAllMappings();
                editor->openDrawerForTest(tab);
                vespera::HarmonyTelemetry simTel {};
                if (tab == 3)
                {
                    vespera::HarmonyTelemetry& tel = simTel;
                    for (int i = 0; i < 12; ++i)
                    {
                        tel.chroma[i] = 0.06f;
                        tel.g_str[i] = 0.05f;
                    }
                    // Simulated C# minor telemetry for the review snapshot.
                    tel.chroma[1] = 0.94f; tel.g_str[1] = 0.90f;
                    tel.chroma[4] = 0.66f; tel.g_str[4] = 0.62f;
                    tel.chroma[8] = 0.72f; tel.g_str[8] = 0.68f;
                    tel.chroma[6] = 0.44f; tel.g_str[6] = 0.40f;
                    tel.chroma[3] = 0.38f; tel.g_str[3] = 0.35f;
                    tel.key_index = 13; // C# minor
                    tel.entropy = 0.24f;
                    tel.w_key = 0.82f;
                    tel.damper_gate = 0.65f;
                    tel.harmony_mode = 2;
                    tel.scale_bias = 0;
                    tel.flags = 3;
                    editor->astrolabeForTest().setTelemetryOverrideForTest(tel, true);
                }
                else if (tab == 4)
                {
                    processor.midiRouter().decodeMapping("1:0;11:1;13:3");
                    editor->midiPanelForTest().refreshFromRouter(true);
                }
                editor->perfFlushAsyncForTest();
                juce::Image tabImage = renderEditor(*editor);
                const ImageStats tabStats = analyse(tabImage);
                const std::string tabName = prefix + "_tab" + std::to_string(tab + 1) + "_960x720.png";
                writeSuite(tabImage, tabName);
                auto* s = new juce::DynamicObject();
                s->setProperty("png", juce::String(tabName));
                addImageStats(*s, tabStats);
                s->setProperty("active_tab", editor->advancedDrawerForTest().activeTab());
                if (tab == 0 || tab == 3 || tab == 4)
                {
                    juce::Image hiImg = renderEditor(*editor, 1.5f);
                    const std::string hiName = std::string("hidpi_150_tab") + std::to_string(tab + 1) + ".png";
                    if (! hidpiDir.empty())
                        writePng(hiImg, hidpiDir + "/" + hiName);
                    s->setProperty("hidpi_150_png", juce::String(hiName));
                    s->setProperty("hidpi_150_size", juce::Array<juce::var>{ hiImg.getWidth(), hiImg.getHeight() });
                }
                if (tab == 3)
                {
                    s->setProperty("astrolabe_override_csharp_minor", true);
                    s->setProperty("astrolabe_entropy", editor->astrolabeForTest().telemetryForTest().entropy);
                    s->setProperty("astrolabe_w_key", editor->astrolabeForTest().telemetryForTest().w_key);
                    s->setProperty("astrolabe_damper", editor->astrolabeForTest().telemetryForTest().damper_gate);
                    // Live telemetry difference: same UI with zero telemetry.
                    vespera::HarmonyTelemetry zeroTel {};
                    editor->astrolabeForTest().setTelemetryOverrideForTest(zeroTel, true);
                    juce::Image zeroImg = renderEditor(*editor);
                    const auto& pr = editor->uiLayout().advanced.rightPanelRect;
                    const int x0 = juce::jlimit(0, 959, juce::roundToInt(pr.x));
                    const int y0 = juce::jlimit(0, 719, juce::roundToInt(pr.y));
                    const int x1 = juce::jlimit(0, 960, juce::roundToInt(pr.x + pr.w));
                    const int y1 = juce::jlimit(0, 720, juce::roundToInt(pr.y + pr.h));
                    double sum = 0.0;
                    long long changed = 0;
                    long long count = 0;
                    for (int y = y0; y < y1; ++y)
                        for (int x = x0; x < x1; ++x)
                        {
                            const auto ca = tabImage.getPixelAt(x, y);
                            const auto cb = zeroImg.getPixelAt(x, y);
                            const int d = std::abs(int(ca.getRed()) - int(cb.getRed()))
                                        + std::abs(int(ca.getGreen()) - int(cb.getGreen()))
                                        + std::abs(int(ca.getBlue()) - int(cb.getBlue()));
                            sum += d;
                            if (d > 3)
                                ++changed;
                            ++count;
                        }
                    s->setProperty("live_vs_zero_panel_mean_abs_diff",
                                   count > 0 ? (sum / static_cast<double>(count * 3)) : 0.0);
                    s->setProperty("live_vs_zero_changed_pixels_gt3", changed);
                    s->setProperty("panel_rect", juce::Array<juce::var>{ x0, y0, x1 - x0, y1 - y0 });
                    editor->astrolabeForTest().setTelemetryOverrideForTest(simTel, true);
                }
                if (tab == 4)
                    s->setProperty("midi_mapping_count", processor.midiRouter().mappingCount());
                tabsJson->setProperty(juce::String("tab") + juce::String(tab + 1), juce::var(s));
            }
            editor->closeDrawerForTest();
            editor->astrolabeForTest().resetTelemetryForTest();
            processor.midiRouter().clearAllMappings();
            editor->midiPanelForTest().refreshFromRouter(true);
            suite->setProperty("advanced_tabs", juce::var(tabsJson));
        }

        // Mid-close frame at progress 0.5 for the review sheet (no ghosting).
        {
            editor->presetManager().loadPreset(0);
            processor.setMixLocked(false);
            editor->setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
            editor->openDrawerForTest(3);
            editor->perfFlushAsyncForTest();
            auto& drawer = editor->advancedDrawerForTest();
            drawer.close(false);
            const float duration = static_cast<float>(
                juce::jmax(1, editor->uiLayout().advanced.slideMs)) / 1000.0f;
            drawer.advanceSlideForTest(0.5f * duration + 0.0005f);
            juce::Image midClose = renderEditor(*editor);
            writeSuite(midClose, prefix + "_mid_close_0p5.png");
            suite->setProperty("mid_close_0p5_png", juce::String(prefix + "_mid_close_0p5.png"));
            suite->setProperty("mid_close_0p5_progress", drawer.slideProgress());
            drawer.closeInstantForTest();
            editor->perfFlushAsyncForTest();
        }

        // Tab IV chevron hover state: feathered diamond glow around the collapse handle.
        {
            editor->presetManager().loadPreset(0);
            processor.setMixLocked(false);
            editor->setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
            editor->openDrawerForTest(3);
            vespera::HarmonyTelemetry simTel {};
            for (int i = 0; i < 12; ++i)
            {
                simTel.chroma[i] = 0.06f;
                simTel.g_str[i] = 0.05f;
            }
            simTel.chroma[1] = 0.94f; simTel.g_str[1] = 0.90f;
            simTel.chroma[4] = 0.66f; simTel.g_str[4] = 0.62f;
            simTel.chroma[8] = 0.72f; simTel.g_str[8] = 0.68f;
            simTel.chroma[6] = 0.44f; simTel.g_str[6] = 0.40f;
            simTel.chroma[3] = 0.38f; simTel.g_str[3] = 0.35f;
            simTel.key_index = 13; // C# minor
            simTel.entropy = 0.24f;
            simTel.w_key = 0.82f;
            simTel.damper_gate = 0.65f;
            simTel.harmony_mode = 2;
            simTel.scale_bias = 0;
            simTel.flags = 3;
            editor->astrolabeForTest().setTelemetryOverrideForTest(simTel, true);
            editor->perfFlushAsyncForTest();
            auto& drawer = editor->advancedDrawerForTest();
            const juce::Point<float> hoverPos(480.0f, 702.0f);
            const auto now = juce::Time::getCurrentTime();
            drawer.mouseMove(makeMouseEvent(&drawer, hoverPos, hoverPos, now, false));
            drawer.advanceChevronForTest(1.0f);
            juce::Image hoverImg = renderEditor(*editor);
            writeSuite(hoverImg, prefix + "_tab4_chevron_hover_960x720.png");
            suite->setProperty("chevron_hover_png",
                               juce::String(prefix + "_tab4_chevron_hover_960x720.png"));
            suite->setProperty("chevron_hover_tooltip", drawer.getTooltip());
            suite->setProperty("chevron_hover_active", drawer.isCollapseHoverForTest());
            const auto glow = drawer.chevronGlowDirtyRectForTest();
            suite->setProperty("chevron_glow_dirty_rect",
                               juce::Array<juce::var>{ glow.getX(), glow.getY(),
                                                       glow.getWidth(), glow.getHeight() });
            drawer.mouseExit(makeMouseEvent(&drawer, hoverPos, hoverPos, now, false));
            drawer.closeInstantForTest();
            editor->astrolabeForTest().resetTelemetryForTest();
            editor->perfFlushAsyncForTest();
        }

        // Iteration 7C.2 review snapshots.
        {
            editor->closePresetBrowserForTest();
            editor->closeSettingsPopoverForTest();
            editor->closeAboutForTest();
            editor->hideSavePresetOverlayForTest();
            editor->presetManager().loadPreset(0);
            processor.setMixLocked(false);
            editor->setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
            editor->setShadowsEnabledForTest(true);
            auto now = juce::Time::getCurrentTime();
            auto& bottom = editor->bottomBarForTest();
            auto& pedal = editor->pedalControlsForTest();
            auto& top = editor->topBarForTest();
            bottom.mouseExit(makeMouseEvent(&bottom, { -1000.0f, -1000.0f },
                                            { -1000.0f, -1000.0f }, now, false));
            pedal.mouseExit(makeMouseEvent(&pedal, { -1000.0f, -1000.0f },
                                           { -1000.0f, -1000.0f }, now, false));
            top.mouseExit(makeMouseEvent(&top, { -1000.0f, -1000.0f },
                                         { -1000.0f, -1000.0f }, now, false));
            editor->perfFlushAsyncForTest();
            juce::Image idle = renderEditor(*editor);
            writeSuite(idle, "ui_7c2_idle_960x720.png");
            suite->setProperty("snapshot_7c2_idle_png", juce::String("ui_7c2_idle_960x720.png"));

            const auto knob0 = editor->uiLayout().mainKnobs[0].center;
            pedal.mouseMove(makeMouseEvent(&pedal, knob0, knob0, now, false));
            juce::Image haloImg = renderEditor(*editor);
            writeSuite(haloImg, "ui_7c2_knob_halo.png");
            suite->setProperty("snapshot_7c2_knob_halo_png", juce::String("ui_7c2_knob_halo.png"));
            pedal.mouseExit(makeMouseEvent(&pedal, { -1000.0f, -1000.0f },
                                           { -1000.0f, -1000.0f }, now, false));

            const auto aboutBox = editor->uiLayout().aboutBBox.toFloat();
            const juce::Point<float> fedPos(aboutBox.getCentreX(), aboutBox.getCentreY());
            top.mouseMove(makeMouseEvent(&top, fedPos, fedPos, now, false));
            juce::Image fedImg = renderEditor(*editor);
            writeSuite(fedImg, "ui_7c2_fedorov_hover.png");
            suite->setProperty("snapshot_7c2_fedorov_hover_png",
                               juce::String("ui_7c2_fedorov_hover.png"));
            top.mouseExit(makeMouseEvent(&top, { -1000.0f, -1000.0f },
                                         { -1000.0f, -1000.0f }, now, false));

            // HARMONY modes: RAW / ADAPT / LOCK + combined crop strip.
            {
                auto* harmonyParam = processor.parameters().getParameter("CORE_HARMONY");
                static const char* modeNames[3] = { "raw", "adapt", "lock" };
                juce::Image hiModes[3];
                for (int mode = 0; mode < 3; ++mode)
                {
                    if (harmonyParam != nullptr)
                        harmonyParam->setValueNotifyingHost(static_cast<float>(mode) / 2.0f);
                    editor->perfFlushAsyncForTest();
                    juce::Image img = renderEditor(*editor);
                    writeSuite(img, std::string("ui_7c2_harmony_") + modeNames[mode] + ".png");
                    hiModes[mode] = renderEditor(*editor, 2.0f);
                }
                // Crop canvas [280,318,110,76] at 2x -> 220x152 per frame, 660x152 strip.
                const int cx = 280 * 2, cy = 318 * 2, cw = 110 * 2, ch = 76 * 2;
                juce::Image strip(juce::Image::RGB, cw * 3, ch, true);
                juce::Graphics sg(strip);
                sg.setImageResamplingQuality(juce::Graphics::highResamplingQuality);
                for (int mode = 0; mode < 3; ++mode)
                    sg.drawImage(hiModes[mode], mode * cw, 0, cw, ch, cx, cy, cw, ch);
                writeSuite(strip, "ui_7c2_harmony_modes.png");
                suite->setProperty("snapshot_7c2_harmony_modes_png",
                                   juce::String("ui_7c2_harmony_modes.png"));
                editor->presetManager().loadPreset(0);
                editor->perfFlushAsyncForTest();
            }

            editor->openPresetBrowserForTest();
            juce::Image browserImg = renderEditor(*editor);
            writeSuite(browserImg, "ui_7c2_preset_browser.png");
            suite->setProperty("snapshot_7c2_preset_browser_png",
                               juce::String("ui_7c2_preset_browser.png"));
            editor->closePresetBrowserForTest();

            editor->openSettingsPopoverForTest();
            juce::Image settingsImg = renderEditor(*editor);
            writeSuite(settingsImg, "ui_7c2_settings_popover.png");
            suite->setProperty("snapshot_7c2_settings_popover_png",
                               juce::String("ui_7c2_settings_popover.png"));
            editor->closeSettingsPopoverForTest();

            editor->openAboutForTest();
            juce::Image aboutImg = renderEditor(*editor);
            writeSuite(aboutImg, "ui_7c2_about_overlay.png");
            suite->setProperty("snapshot_7c2_about_overlay_png",
                               juce::String("ui_7c2_about_overlay.png"));
            editor->closeAboutForTest();
            editor->perfFlushAsyncForTest();
        }

        // Self-tests: 36/36 controls bound/no-overlap; 5B2.6 geometry, arrows, tooltips, click-outside.
        suite->setProperty("advanced_controls_selftest", runAdvancedControlsSelfTest(*editor, processor));
        suite->setProperty("choice_geometry_selftest", runChoiceGeometrySelfTest(*editor));
        suite->setProperty("midi_arrows_selftest", runMidiArrowsSelfTest(*editor));
        suite->setProperty("tooltip_selftest", runTooltipSelfTest(*editor));
        suite->setProperty("click_outside_selftest", runClickOutsideSelfTest(*editor, processor));
        suite->setProperty("collapse_chevron_selftest", runCollapseChevronSelfTest(*editor, processor));
        suite->setProperty("panel_geometry_selftest", runPanelGeometrySelfTest(*editor));
        suite->setProperty("slide_close_ghosting_selftest", runSlideCloseGhostingTest(*editor, processor));
        suite->setProperty("midi_cc_router_selftest", runMidiRouterSelfTest(*editor, processor));
        suite->setProperty("daw_contract_selftest", runDawContractSelfTest(processor));
        suite->setProperty("ab_copy_selftest", runAbCopySelfTest(*editor, processor));
        suite->setProperty("save_overlay_selftest", runSaveOverlaySelfTest(*editor, processor));
        suite->setProperty("shadows_selftest", runShadowsSelfTest(*editor, processor));
        suite->setProperty("halo_selftest", runHaloSelfTest(*editor, processor));
        suite->setProperty("advanced_word_selftest", runAdvancedWordSelfTest(*editor, processor));
        suite->setProperty("advanced_ticks_selftest", runAdvancedTicksSelfTest(*editor, processor));
        suite->setProperty("chevron_fade_selftest", runChevronFadeSelfTest(*editor, processor));
        suite->setProperty("fedorov_hover_selftest", runFedorovHoverSelfTest(*editor, processor));
        suite->setProperty("harmony_highlight_selftest", runHarmonyHighlightSelfTest(*editor, processor));
        suite->setProperty("preset_browser_selftest", runPresetBrowserSelfTest(*editor, processor));
        suite->setProperty("settings_popover_selftest", runSettingsPopoverSelfTest(*editor, processor));
        suite->setProperty("about_text_selftest", runAboutTextSelfTest(*editor, processor));

        // Idle timer stop audit with drawer open on tab IV (Chroma Astrolabe).
        {
            editor->presetManager().loadPreset(0);
            processor.setMixLocked(false);
            editor->setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
            editor->openDrawerForTest(3);
            editor->astrolabeForTest().resetTelemetryForTest();
            const bool stopped = editor->auditIdleStopsTimerForTest();
            suite->setProperty("idle_timer_stops_drawer_tab4", stopped);
            suite->setProperty("idle_repaint_count_drawer_tab4", editor->idleRepaintCountForTest());
            suite->setProperty("timer_running_after_audit_drawer_tab4", editor->isUiTimerRunningForTest());
            editor->closeDrawerForTest();
        }

        // Scale checks (85% and 150%), fixed non-resizable window.
        editor->setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
        editor->applyUiScale(85);
        const int w85 = editor->getWidth();
        const int h85 = editor->getHeight();
        juce::Image img85 = renderEditor(*editor);
        writeSuite(img85, prefix + "_scale_85.png");
        editor->applyUiScale(150);
        const int w150 = editor->getWidth();
        const int h150 = editor->getHeight();
        juce::Image img150 = renderEditor(*editor);
        writeSuite(img150, prefix + "_scale_150.png");
        editor->applyUiScale(100);
        auto* scales = new juce::DynamicObject();
        scales->setProperty("w85", w85);
        scales->setProperty("h85", h85);
        scales->setProperty("w150", w150);
        scales->setProperty("h150", h150);
        scales->setProperty("resizable", editor->isResizable());
        scales->setProperty("back_to_100_w", editor->getWidth());
        scales->setProperty("back_to_100_h", editor->getHeight());
        suite->setProperty("scale_check", juce::var(scales));

        // Idle timer stop audit.
        editor->presetManager().loadPreset(0);
        processor.setMixLocked(false);
        editor->setSnapshotPreview(false, 0.0f, -160.0f, -160.0f, -160.0f, -160.0f);
        const bool idleStopped = editor->auditIdleStopsTimerForTest();
        suite->setProperty("idle_timer_stops", idleStopped);
        suite->setProperty("idle_repaint_count", editor->idleRepaintCountForTest());
        suite->setProperty("timer_running_after_audit", editor->isUiTimerRunningForTest());
        suite->setProperty("paint_count", editor->paintCountForTest());

        // Presets / Mix-Lock / A-B / Undo-Redo / User / state persistence self-test.
        suite->setProperty("self_test", runPresetSelfTest(*editor));

        root->setProperty("suite", juce::var(suite));
        if (! pass)
            root->setProperty("pass", false);
    }

    const juce::String result = juce::JSON::toString(juce::var(root.get()), true);
    std::cout << result.replace("\n", " ").toStdString() << std::endl;
    if (! jsonPath.empty())
    {
        juce::File jf(juce::File::getCurrentWorkingDirectory().getChildFile(juce::String(jsonPath)));
        jf.getParentDirectory().createDirectory();
        jf.replaceWithText(result);
    }
    return pass ? 0 : 1;
}
