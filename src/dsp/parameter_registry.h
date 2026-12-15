// VESPERA - frozen registry of 48 plugin parameters (Iteration 1B).
// Pure C++20: no JUCE / plugin-state / file I/O. Single source of truth for
// vespera_dsp, vespera_cli and the VST3/Standalone parameter layout.
// Values and strings are bit-identical to docs/PARAMETER_REGISTRY.md.
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <cstring>

namespace vespera
{

enum class ParamType : uint8_t
{
    Float = 0,
    Choice = 1,
    Bool = 2
};

struct ParamSpec
{
    const char* id;
    const char* displayName;
    ParamType type;
    float minValue;
    float maxValue;
    float defaultValue;
    bool logarithmic;
    const char* choiceLabels;   // pipe separated, nullptr for Float
    const char* rangeText;      // exact registry range/options text (no backticks)
    const char* defaultText;    // exact registry default text
    const char* skewText;       // exact registry unit/skew text
};

enum class Param : uint8_t
{
    CORE_WARMTH = 0,
    CORE_CHAMBER = 1,
    CORE_STRINGS = 2,
    CORE_STRETCH = 3,
    CORE_SHEEN = 4,
    CORE_PEDAL = 5,
    CORE_HARMONY = 6,
    CORE_VOICING = 7,
    CORE_CHAMBER_ON = 8,
    CORE_AETHER_ON = 9,
    SYS_MIX = 10,
    SYS_OUTPUT = 11,
    SYS_MIDI_CHANNEL = 12,
    ADV_INPUT_TRIM = 13,
    ADV_HAMMER_ATTACK = 14,
    ADV_TRIODE_BIAS = 15,
    ADV_OPTO_SUSTAIN = 16,
    ADV_BODY_SIZE = 17,
    ADV_BODY_DAMPING = 18,
    ADV_FHOLE_AIR = 19,
    ADV_FEEDBACK_BLOOM = 20,
    ADV_STR_MODE = 21,
    ADV_STR_DECAY = 22,
    ADV_STR_BRIGHTNESS = 23,
    ADV_STR_INHARMONICITY = 24,
    ADV_STR_DETUNE = 25,
    ADV_STR_CHAMBER_SEND = 26,
    ADV_STR_SWELL_MS = 27,
    ADV_STR_OCTAVE_SPAN = 28,
    ADV_AETH_TRANSIENT_CUT = 29,
    ADV_AETH_LOW_DECAY = 30,
    ADV_AETH_AIR_FREQ = 31,
    ADV_AETH_CFWR_SHIMMER = 32,
    ADV_AETH_DISPERSION = 33,
    ADV_AETH_PREDELAY_MS = 34,
    ADV_AETH_DAMPER_DEPTH = 35,
    ADV_AETH_MOD_DEPTH = 36,
    ADV_ML_ADAPT_SPEED = 37,
    ADV_ML_ADAPT_DEPTH = 38,
    ADV_ML_ENTROPY_GUARD = 39,
    ADV_ML_CHORD_SENS = 40,
    ADV_ML_DAMPER_HOLD_MS = 41,
    ADV_ML_SCALE_BIAS = 42,
    ADV_SOUNDBOARD_WIDTH = 43,
    ADV_SUB_ANCHOR_HZ = 44,
    ADV_OPTO_POSITION = 45,
    ADV_AETHER_LATCH = 46,
    ADV_ROUTING_MODE = 47,
    kParamCount = 48
};

constexpr std::size_t kParamCount = 48;

inline constexpr std::array<ParamSpec, kParamCount> kParamSpecs = {{
    { "CORE_WARMTH", "Warmth", ParamType::Float, 0.0f, 100.0f, 35.0f, false, nullptr, "0.0 .. 100.0", "35.0", "% / lin" },
    { "CORE_CHAMBER", "Chamber", ParamType::Float, 0.0f, 100.0f, 50.0f, false, nullptr, "0.0 .. 100.0", "50.0", "% / lin" },
    { "CORE_STRINGS", "Strings", ParamType::Float, 0.0f, 100.0f, 35.0f, false, nullptr, "0.0 .. 100.0", "35.0", "% / lin" },
    { "CORE_STRETCH", "Stretch", ParamType::Float, 0.5f, 12.0f, 4.0f, true, nullptr, "0.5 .. 12.0", "4.0", "s / log" },
    { "CORE_SHEEN", "Sheen", ParamType::Float, 0.0f, 100.0f, 45.0f, false, nullptr, "0.0 .. 100.0", "45.0", "% / lin" },
    { "CORE_PEDAL", "Pedal", ParamType::Float, 0.0f, 100.0f, 40.0f, false, nullptr, "0.0 .. 100.0", "40.0", "% / lin" },
    { "CORE_HARMONY", "Harmony", ParamType::Choice, 0.0f, 2.0f, 1.0f, false, "RAW|ADAPT|LOCK", "RAW, ADAPT, LOCK", "ADAPT", "3-pos" },
    { "CORE_VOICING", "Voicing", ParamType::Choice, 0.0f, 2.0f, 0.0f, false, "PIANO|CELLO|ORGAN", "PIANO, CELLO, ORGAN", "PIANO", "3-pos" },
    { "CORE_CHAMBER_ON", "Chamber", ParamType::Bool, 0.0f, 1.0f, 1.0f, false, "OFF|ON", "OFF, ON", "ON", "switch" },
    { "CORE_AETHER_ON", "Aether", ParamType::Bool, 0.0f, 1.0f, 1.0f, false, "OFF|ON", "OFF, ON", "ON", "switch" },
    { "SYS_MIX", "Mix", ParamType::Float, 0.0f, 100.0f, 100.0f, false, nullptr, "0.0 .. 100.0", "100.0", "% / lin" },
    { "SYS_OUTPUT", "Output", ParamType::Float, -24.0f, +12.0f, 0.0f, false, nullptr, "-24.0 .. +12.0", "0.0", "dB / lin" },
    { "SYS_MIDI_CHANNEL", "MIDI Channel", ParamType::Choice, 0.0f, 16.0f, 0.0f, false, "Omni|1|2|3|4|5|6|7|8|9|10|11|12|13|14|15|16", "Omni, 1 .. 16", "Omni", "17-pos" },
    { "ADV_INPUT_TRIM", "Input Trim", ParamType::Float, -12.0f, +12.0f, 0.0f, false, nullptr, "-12.0 .. +12.0", "0.0", "dB / lin" },
    { "ADV_HAMMER_ATTACK", "Hammer Felt", ParamType::Float, 0.0f, 100.0f, 40.0f, false, nullptr, "0.0 .. 100.0", "40.0", "% / lin" },
    { "ADV_TRIODE_BIAS", "Triode Bias", ParamType::Float, 0.0f, 100.0f, 45.0f, false, nullptr, "0.0 .. 100.0", "45.0", "% / lin" },
    { "ADV_OPTO_SUSTAIN", "Opto Sustain", ParamType::Float, 0.0f, 100.0f, 35.0f, false, nullptr, "0.0 .. 100.0", "35.0", "% / lin" },
    { "ADV_BODY_SIZE", "Body Size", ParamType::Float, 0.80f, 1.25f, 1.00f, false, nullptr, "0.80 .. 1.25", "1.00", "\xc3\x97 / lin" },
    { "ADV_BODY_DAMPING", "Wood Damping", ParamType::Float, 0.0f, 100.0f, 45.0f, false, nullptr, "0.0 .. 100.0", "45.0", "% / lin" },
    { "ADV_FHOLE_AIR", "F-Hole Air", ParamType::Float, 0.0f, 100.0f, 50.0f, false, nullptr, "0.0 .. 100.0", "50.0", "% / lin" },
    { "ADV_FEEDBACK_BLOOM", "Acoustic Bloom", ParamType::Float, 0.0f, 100.0f, 20.0f, false, nullptr, "0.0 .. 100.0", "20.0", "% / lin" },
    { "ADV_STR_MODE", "Harp Mode", ParamType::Choice, 0.0f, 2.0f, 0.0f, false, "Piano|Cello|Drone", "Piano, Cello, Drone", "Piano", "3-pos" },
    { "ADV_STR_DECAY", "String Decay", ParamType::Float, 0.5f, 8.0f, 2.8f, true, nullptr, "0.5 .. 8.0", "2.8", "s / log" },
    { "ADV_STR_BRIGHTNESS", "String Tone", ParamType::Float, 1500.0f, 8000.0f, 4500.0f, true, nullptr, "1500 .. 8000", "4500", "Hz / log" },
    { "ADV_STR_INHARMONICITY", "Dispersion", ParamType::Float, 0.0f, 100.0f, 25.0f, false, nullptr, "0.0 .. 100.0", "25.0", "% / lin" },
    { "ADV_STR_DETUNE", "Micro Detune", ParamType::Float, 0.0f, 10.0f, 2.5f, false, nullptr, "0.0 .. 10.0", "2.5", "ct / lin" },
    { "ADV_STR_CHAMBER_SEND", "Bridge Coupling", ParamType::Float, 0.0f, 100.0f, 65.0f, false, nullptr, "0.0 .. 100.0", "65.0", "% / lin" },
    { "ADV_STR_SWELL_MS", "Bow Swell", ParamType::Float, 0.0f, 150.0f, 15.0f, false, nullptr, "0.0 .. 150.0", "15.0", "ms / lin" },
    { "ADV_STR_OCTAVE_SPAN", "Register Span", ParamType::Choice, 0.0f, 2.0f, 1.0f, false, "Low|Balanced|Upper", "Low, Balanced, Upper", "Balanced", "3-pos" },
    { "ADV_AETH_TRANSIENT_CUT", "Pluck Suppress", ParamType::Float, 0.0f, 100.0f, 75.0f, false, nullptr, "0.0 .. 100.0", "75.0", "% / lin" },
    { "ADV_AETH_LOW_DECAY", "Low Decay", ParamType::Float, 0.3f, 2.0f, 0.7f, true, nullptr, "0.3 .. 2.0", "0.7", "s / log" },
    { "ADV_AETH_AIR_FREQ", "Air Pivot", ParamType::Float, 1200.0f, 5000.0f, 2200.0f, true, nullptr, "1200 .. 5000", "2200", "Hz / log" },
    { "ADV_AETH_CFWR_SHIMMER", "Harmonic Halo", ParamType::Float, 0.0f, 100.0f, 35.0f, false, nullptr, "0.0 .. 100.0", "35.0", "% / lin" },
    { "ADV_AETH_DISPERSION", "Plate Spread", ParamType::Float, 0.0f, 100.0f, 60.0f, false, nullptr, "0.0 .. 100.0", "60.0", "% / lin" },
    { "ADV_AETH_PREDELAY_MS", "Pre-Delay", ParamType::Float, 0.0f, 60.0f, 22.0f, false, nullptr, "0.0 .. 60.0", "22.0", "ms / lin" },
    { "ADV_AETH_DAMPER_DEPTH", "Piano Damper", ParamType::Float, 0.0f, 100.0f, 65.0f, false, nullptr, "0.0 .. 100.0", "65.0", "% / lin" },
    { "ADV_AETH_MOD_DEPTH", "Silk Motion", ParamType::Float, 0.0f, 100.0f, 35.0f, false, nullptr, "0.0 .. 100.0", "35.0", "% / lin" },
    { "ADV_ML_ADAPT_SPEED", "Key Memory", ParamType::Float, 3.0f, 20.0f, 8.0f, true, nullptr, "3.0 .. 20.0", "8.0", "s / log" },
    { "ADV_ML_ADAPT_DEPTH", "Key Pull", ParamType::Float, 0.0f, 100.0f, 65.0f, false, nullptr, "0.0 .. 100.0", "65.0", "% / lin" },
    { "ADV_ML_ENTROPY_GUARD", "Chromatic Guard", ParamType::Float, 0.0f, 100.0f, 70.0f, false, nullptr, "0.0 .. 100.0", "70.0", "% / lin" },
    { "ADV_ML_CHORD_SENS", "Damper Trigger", ParamType::Float, 0.0f, 100.0f, 60.0f, false, nullptr, "0.0 .. 100.0", "60.0", "% / lin" },
    { "ADV_ML_DAMPER_HOLD_MS", "Damper Wipe", ParamType::Float, 60.0f, 240.0f, 120.0f, false, nullptr, "60.0 .. 240.0", "120.0", "ms / lin" },
    { "ADV_ML_SCALE_BIAS", "Harmonic Bias", ParamType::Choice, 0.0f, 3.0f, 0.0f, false, "Auto (ML)|Chromatic|Major/Minor|Dark Modal", "Auto (ML), Chromatic, Major/Minor, Dark Modal", "Auto (ML)", "4-pos" },
    { "ADV_SOUNDBOARD_WIDTH", "Stereo Stage", ParamType::Float, 0.0f, 100.0f, 70.0f, false, nullptr, "0.0 .. 100.0", "70.0", "% / lin" },
    { "ADV_SUB_ANCHOR_HZ", "Mono Anchor", ParamType::Float, 60.0f, 180.0f, 110.0f, true, nullptr, "60.0 .. 180.0", "110.0", "Hz / log" },
    { "ADV_OPTO_POSITION", "Opto Position", ParamType::Choice, 0.0f, 1.0f, 1.0f, false, "Pre-Chamber|Post-Chamber", "Pre-Chamber, Post-Chamber", "Post-Chamber", "2-pos" },
    { "ADV_AETHER_LATCH", "Aether Switch", ParamType::Choice, 0.0f, 1.0f, 0.0f, false, "Latch|Momentary Freeze", "Latch, Momentary Freeze", "Latch", "2-pos" },
    { "ADV_ROUTING_MODE", "Pole Routing", ParamType::Choice, 0.0f, 2.0f, 0.0f, false, "Serial|Parallel|Strings \xe2\x86\x92 Aether", "Serial, Parallel, Strings \xe2\x86\x92 Aether", "Serial", "3-pos" },
}};

struct alignas(64) ParameterSnapshot
{
    std::array<float, kParamCount> values{};

    float& operator[](Param p) noexcept { return values[static_cast<std::size_t>(p)]; }
    const float& operator[](Param p) const noexcept { return values[static_cast<std::size_t>(p)]; }

    bool flag(Param p) const noexcept { return values[static_cast<std::size_t>(p)] >= 0.5f; }
    int choice(Param p) const noexcept
    {
        return static_cast<int>(values[static_cast<std::size_t>(p)] + 0.5f);
    }
};

inline ParameterSnapshot makeDefaultSnapshot() noexcept
{
    ParameterSnapshot snapshot;
    for (std::size_t i = 0; i < kParamSpecs.size(); ++i)
        snapshot.values[i] = kParamSpecs[i].defaultValue;
    return snapshot;
}

inline int findParamIndex(const char* id) noexcept
{
    if (id == nullptr)
        return -1;
    for (std::size_t i = 0; i < kParamSpecs.size(); ++i)
        if (std::strcmp(kParamSpecs[i].id, id) == 0)
            return static_cast<int>(i);
    return -1;
}

inline const char* paramTypeName(ParamType type) noexcept
{
    switch (type)
    {
        case ParamType::Float: return "Float";
        case ParamType::Choice: return "Choice";
        case ParamType::Bool: return "Bool";
    }
    return "Unknown";
}

static_assert(kParamCount == 48, "VESPERA 48-parameter contract is exactly 48 parameters");
static_assert(kParamSpecs.size() == 48, "registry table must hold 48 parameters");

} // namespace vespera
