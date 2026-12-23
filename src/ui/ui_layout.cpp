#include "ui_layout.h"

#include <BinaryData.h>

namespace vespera
{
namespace
{
juce::var parseJson(const char* data, int size)
{
    if (data == nullptr || size <= 0)
        return {};
    const juce::String text = juce::String::fromUTF8(data, size);
    return juce::JSON::parse(text);
}

const juce::var& prop(const juce::var& obj, const char* key)
{
    static const juce::var empty;
    if (auto* dyn = obj.getDynamicObject())
        return dyn->getProperty(key);
    return empty;
}

float toFloat(const juce::var& v, float fallback = 0.0f)
{
    if (v.isVoid() || v.isUndefined())
        return fallback;
    if (v.isBool())
        return static_cast<bool>(v) ? 1.0f : 0.0f;
    return static_cast<float>(v);
}

juce::String toStr(const juce::var& v)
{
    return v.toString();
}

UiPoint pointFromArray(const juce::var& v)
{
    if (auto* arr = v.getArray())
        if (arr->size() >= 2)
            return { toFloat((*arr)[0]), toFloat((*arr)[1]) };
    return {};
}

UiRect rectFromArray(const juce::var& v)
{
    if (auto* arr = v.getArray())
        if (arr->size() >= 4)
            return { toFloat((*arr)[0]), toFloat((*arr)[1]),
                     toFloat((*arr)[2]), toFloat((*arr)[3]) };
    return {};
}

juce::Colour colourFromHex(const juce::String& s, juce::Colour fallback)
{
    const auto t = s.trim();
    if (t.startsWith("#") && t.length() == 7)
        return juce::Colour::fromString("FF" + t.substring(1));
    return fallback;
}
} // namespace

UiLayout loadUiLayoutFromBinary()
{
    UiLayout L;
    const juce::var root = parseJson(BinaryData::layout_json, BinaryData::layout_jsonSize);
    const juce::var adv = parseJson(BinaryData::advanced_layout_json, BinaryData::advanced_layout_jsonSize);

    const auto canvas = prop(root, "canvas");
    L.canvasW = toFloat(prop(canvas, "width"), 960.0f);
    L.canvasH = toFloat(prop(canvas, "height"), 720.0f);

    const auto bg = prop(root, "background");
    L.consoleAsset = toStr(prop(bg, "asset"));

    const auto pedal = prop(root, "pedal");
    L.pedalRect = rectFromArray(prop(pedal, "canvas_square_rect"));
    if (auto* plates = prop(pedal, "plates").getArray())
        for (int i = 0; i < juce::jmin(5, plates->size()); ++i)
            L.plateAssets[static_cast<std::size_t>(i)] = toStr(prop((*plates)[i], "asset"));
    L.alphaAsset = toStr(prop(prop(pedal, "alpha_mask"), "asset"));

    const auto controls = prop(root, "controls");
    if (auto* knobs = prop(controls, "main_knobs").getArray())
    {
        for (int i = 0; i < juce::jmin(6, knobs->size()); ++i)
        {
            const auto& k = (*knobs)[i];
            L.mainKnobs[static_cast<std::size_t>(i)] = {
                toStr(prop(k, "id")), toStr(prop(k, "label")),
                pointFromArray(prop(k, "center_canvas")),
                toFloat(prop(k, "sprite_diameter_canvas"), 48.0f)
            };
        }
    }

    const auto harmony = prop(controls, "harmony");
    L.harmonyCenter = pointFromArray(prop(harmony, "center_canvas"));
    L.harmonyDrawRect = rectFromArray(prop(harmony, "draw_rect_canvas"));
    if (auto* labels = prop(harmony, "labels").getArray())
        for (const auto& l : *labels)
            L.harmonyLabels.add(toStr(l));

    const auto voicing = prop(controls, "voicing");
    L.voicingCenter = pointFromArray(prop(voicing, "center_canvas"));
    L.voicingDiameter = toFloat(prop(voicing, "sprite_diameter_canvas"), 44.0f);
    const auto vpoints = prop(voicing, "angles");
    const char* vnames[3] = { "PIANO", "CELLO", "ORGAN" };
    for (int i = 0; i < 3; ++i)
    {
        const auto& vp = prop(vpoints, vnames[i]);
        L.voicing[static_cast<std::size_t>(i)] = {
            vnames[i],
            pointFromArray(prop(vp, "canvas_point")),
            toFloat(prop(vp, "angle_deg_from_top_clockwise"), 0.0f),
            rectFromArray(prop(vp, "label_rect_canvas"))
        };
    }

    const auto fs = prop(controls, "footswitches");
    const char* fnames[2] = { "CHAMBER", "AETHER" };
    for (int i = 0; i < 2; ++i)
    {
        const auto& f = prop(fs, fnames[i]);
        L.footswitches[static_cast<std::size_t>(i)] = {
            fnames[i], toStr(prop(f, "param")),
            pointFromArray(prop(f, "center_canvas")),
            toFloat(prop(f, "diameter_canvas"), 46.67f)
        };
    }

    const auto leds = prop(controls, "leds");
    for (int i = 0; i < 2; ++i)
    {
        const auto& l = prop(leds, fnames[i]);
        const juce::Colour fallback = i == 0 ? L.honey : L.champagne;
        L.leds[static_cast<std::size_t>(i)] = {
            fnames[i], pointFromArray(prop(l, "center_canvas")),
            toFloat(prop(l, "diameter_canvas"), 26.0f),
            colourFromHex(toStr(prop(l, "color")), fallback)
        };
    }

    const auto top = prop(root, "top");
    const auto about = prop(top, "about");
    L.aboutBBox = rectFromArray(prop(about, "bbox"));

    const auto capsule = prop(top, "preset_capsule");
    L.capsuleOuter = rectFromArray(prop(capsule, "outer_rect"));
    L.capsuleInner = rectFromArray(prop(capsule, "inner_rect"));
    L.capsuleText = rectFromArray(prop(capsule, "text_rect"));
    L.leftArrow = pointFromArray(prop(capsule, "left_arrow_center"));
    L.rightArrow = pointFromArray(prop(capsule, "right_arrow_center"));

    if (auto* icons = prop(top, "icons").getArray())
    {
        int idx = 0;
        for (const auto& ic : *icons)
        {
            if (idx >= 4)
                break;
            L.topIcons[static_cast<std::size_t>(idx)] = {
                toStr(prop(ic, "id")), toStr(prop(ic, "label")),
                pointFromArray(prop(ic, "center")),
                rectFromArray(prop(ic, "bbox")),
                rectFromArray(prop(ic, "click_zone"))
            };
            ++idx;
        }
    }

    const auto ab = prop(top, "ab_switch");
    L.abCenter = pointFromArray(prop(ab, "center"));
    L.abRect = rectFromArray(prop(ab, "socket_rect"));
    L.abDrawSize = toFloat(prop(ab, "draw_size_canvas"), 42.0f);

    const auto meters = prop(root, "meters");
    const auto inM = prop(meters, "in");
    const auto outM = prop(meters, "out");
    L.meterInFrame = rectFromArray(prop(inM, "frame_rect"));
    L.meterOutFrame = rectFromArray(prop(outM, "frame_rect"));
    L.groovesIn[0] = rectFromArray(prop(prop(inM, "grooves"), "L"));
    L.groovesIn[1] = rectFromArray(prop(prop(inM, "grooves"), "R"));
    L.groovesOut[0] = rectFromArray(prop(prop(outM, "grooves"), "L"));
    L.groovesOut[1] = rectFromArray(prop(prop(outM, "grooves"), "R"));
    if (auto* ticks = prop(meters, "db_scale").getArray())
        for (int i = 0; i < juce::jmin(6, ticks->size()); ++i)
            L.dbTicks[static_cast<std::size_t>(i)] = {
                toFloat(prop((*ticks)[i], "db")), toFloat(prop((*ticks)[i], "y"))
            };

    const auto bottom = prop(root, "bottom");
    const auto mix = prop(bottom, "mix");
    const auto out = prop(bottom, "out");
    L.mixCenter = pointFromArray(prop(mix, "center"));
    L.outCenter = pointFromArray(prop(out, "center"));
    L.jackKnobDiameter = toFloat(prop(mix, "knob_diameter_canvas"), 44.0f);
    const auto mixLock = prop(bottom, "mix_lock");
    L.mixLockCenter = pointFromArray(prop(mixLock, "center"));
    L.mixLockClick = rectFromArray(prop(mixLock, "click_zone"));
    L.mixLockBBox = rectFromArray(prop(mixLock, "bbox"));
    if (L.mixLockBBox.w <= 0.0f || L.mixLockBBox.h <= 0.0f)
        L.mixLockBBox = { L.mixLockCenter.x - 14.0f, L.mixLockCenter.y - 14.0f, 28.0f, 28.0f };
    const auto ah = prop(bottom, "advanced_handle");
    L.advancedBBox = rectFromArray(prop(ah, "bbox"));
    if (auto* poly = prop(ah, "polygon").getArray())
        for (int i = 0; i < juce::jmin(4, poly->size()); ++i)
            L.advancedPoly[static_cast<std::size_t>(i)] = pointFromArray((*poly)[i]);

    const auto pal = prop(prop(root, "palette"), "colors");
    L.obsidian = colourFromHex(toStr(prop(pal, "obsidian_graphite")), L.obsidian);
    L.graphite = colourFromHex(toStr(prop(pal, "graphite_panel")), L.graphite);
    L.brass = colourFromHex(toStr(prop(pal, "antique_brass")), L.brass);
    L.brassDark = colourFromHex(toStr(prop(pal, "brass_dark")), L.brassDark);
    L.ivory = colourFromHex(toStr(prop(pal, "aged_ivory")), L.ivory);
    L.honey = colourFromHex(toStr(prop(pal, "honey_amber")), L.honey);
    L.champagne = colourFromHex(toStr(prop(pal, "pearl_champagne")), L.champagne);
    L.meterGold = colourFromHex(toStr(prop(pal, "meter_gold")), L.meterGold);

    // About overlay text comes from advanced_layout.json (richer info list).
    const auto ao = prop(adv, "about_overlay");
    L.aboutPanel = rectFromArray(prop(ao, "rect"));
    if (L.aboutPanel.w <= 0.0f)
        L.aboutPanel = { 230.0f, 150.0f, 500.0f, 420.0f };
    L.aboutTitleRect = rectFromArray(prop(ao, "title_rect"));
    L.aboutBodyRect = rectFromArray(prop(ao, "body_rect"));
    L.aboutCloseRect = rectFromArray(prop(ao, "close_rect"));
    L.aboutCurrentVersion = toStr(prop(ao, "current_version"));
    if (L.aboutCurrentVersion.isEmpty())
        L.aboutCurrentVersion = toStr(prop(prop(root, "about_overlay"), "current_version"));
    L.aboutTargetVersion = toStr(prop(ao, "target_version"));
    if (L.aboutTargetVersion.isEmpty())
        L.aboutTargetVersion = toStr(prop(prop(root, "about_overlay"), "target_version"));
    L.aboutTitle = "VESPERA by FEDOROV";
    L.aboutSubtitle = "Luthier Resonator - ML Sympathetic Harp & Bright Stretch Reverb";
    if (auto* info = prop(ao, "info").getArray())
        for (const auto& line : *info)
            L.aboutLines.add(toStr(line));

    return L;
}

float meterDbToY(const UiLayout& layout, float db) noexcept
{
    const auto& t = layout.dbTicks;
    // Ticks are ordered +6 .. -48 with increasing y.
    if (db >= t[0].db)
    {
        const float slope = (t[1].y - t[0].y) / (t[1].db - t[0].db);
        return t[0].y + (db - t[0].db) * slope;
    }
    for (size_t i = 0; i + 1 < t.size(); ++i)
    {
        if (db <= t[i].db && db >= t[i + 1].db)
        {
            const float slope = (t[i + 1].y - t[i].y) / (t[i + 1].db - t[i].db);
            return t[i].y + (db - t[i].db) * slope;
        }
    }
    const size_t n = t.size();
    const float slope = (t[n - 1].y - t[n - 2].y) / (t[n - 1].db - t[n - 2].db);
    return t[n - 1].y + (db - t[n - 1].db) * slope;
}
} // namespace vespera
