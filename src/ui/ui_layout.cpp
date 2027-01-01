#include "ui_layout.h"

#include "parameter_registry.h"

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
    const auto hhr = rectFromArray(prop(harmony, "highlight_rect"));
    if (hhr.w > 0.0f && hhr.h > 0.0f)
        L.harmonyHighlightRect = hhr;
    if (auto* wr = prop(harmony, "word_rects").getArray())
        for (int i = 0; i < juce::jmin(3, wr->size()); ++i)
            L.harmonyWordRects[static_cast<std::size_t>(i)] = rectFromArray((*wr)[i]);
    if (L.harmonyWordRects[0].w <= 0.0f)
    {
        L.harmonyWordRects[0] = { 304.3f, 334.9f, 22.3f, 8.8f };
        L.harmonyWordRects[1] = { 303.5f, 351.3f, 33.7f, 8.7f };
        L.harmonyWordRects[2] = { 304.5f, 367.6f, 26.4f, 8.8f };
    }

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
    const auto ahr = rectFromArray(prop(about, "hover_rect"));
    if (ahr.w > 0.0f && ahr.h > 0.0f)
        L.aboutHoverRect = ahr;

    const auto eff2 = prop(root, "effects_7c2");
    const auto pbr = rectFromArray(prop(prop(eff2, "preset_browser"), "rect"));
    if (pbr.w > 0.0f && pbr.h > 0.0f)
        L.presetBrowserRect = pbr;
    const float pbl = toFloat(prop(prop(eff2, "preset_browser"), "left_width"), 148.0f);
    if (pbl > 0.0f)
        L.presetBrowserLeftWidth = pbl;
    const auto spr = rectFromArray(prop(prop(eff2, "settings_popover"), "rect"));
    if (spr.w > 0.0f && spr.h > 0.0f)
        L.settingsPopoverRect = spr;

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

    const auto abc = prop(top, "ab_copy");
    L.abCopyBBox = rectFromArray(prop(abc, "bbox"));
    if (L.abCopyBBox.w <= 0.0f || L.abCopyBBox.h <= 0.0f)
        L.abCopyBBox = { 142.0f, 126.5f, 18.0f, 18.0f };
    L.abCopyClick = rectFromArray(prop(abc, "click_zone"));
    if (L.abCopyClick.w <= 0.0f || L.abCopyClick.h <= 0.0f)
        L.abCopyClick = { 138.0f, 122.0f, 26.0f, 27.0f };
    L.abCopyCenter = pointFromArray(prop(abc, "center"));
    if (L.abCopyCenter.x <= 0.0f && L.abCopyCenter.y <= 0.0f)
        L.abCopyCenter = { L.abCopyBBox.x + L.abCopyBBox.w * 0.5f,
                           L.abCopyBBox.y + L.abCopyBBox.h * 0.5f };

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
    L.advancedTextRect = rectFromArray(prop(ah, "text_rect"));
    const auto agr = rectFromArray(prop(ah, "glow_rect"));
    if (agr.w > 0.0f && agr.h > 0.0f)
        L.advancedGlowRect = agr;
    if (L.advancedTextRect.w <= 0.0f || L.advancedTextRect.h <= 0.0f)
        L.advancedTextRect = { L.advancedBBox.x + L.advancedBBox.w * 0.5f - 34.0f,
                               L.advancedBBox.y + L.advancedBBox.h * 0.5f - 7.0f, 68.0f, 14.0f };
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
    L.aboutSubtitleRect = rectFromArray(prop(ao, "subtitle_rect"));
    L.aboutDividerRect = rectFromArray(prop(ao, "divider_rect"));
    L.aboutDescriptionRect = rectFromArray(prop(ao, "description_rect"));
    if (auto* sr = prop(ao, "spec_rects").getArray())
        for (int i = 0; i < juce::jmin(2, sr->size()); ++i)
            L.aboutSpecRects[static_cast<std::size_t>(i)] = rectFromArray((*sr)[i]);
    L.aboutFooterRect = rectFromArray(prop(ao, "footer_rect"));
    L.aboutBodyRect = rectFromArray(prop(ao, "body_rect"));
    L.aboutCloseRect = rectFromArray(prop(ao, "close_rect"));
    L.aboutCurrentVersion = toStr(prop(ao, "current_version"));
    if (L.aboutCurrentVersion.isEmpty())
        L.aboutCurrentVersion = toStr(prop(prop(root, "about_overlay"), "current_version"));
    L.aboutTargetVersion = toStr(prop(ao, "target_version"));
    if (L.aboutTargetVersion.isEmpty())
        L.aboutTargetVersion = toStr(prop(prop(root, "about_overlay"), "target_version"));
    L.aboutTitle = toStr(prop(ao, "title"));
    if (L.aboutTitle.isEmpty()) L.aboutTitle = "VESPERA";
    L.aboutSubtitle = toStr(prop(ao, "subtitle"));
    if (L.aboutSubtitle.isEmpty()) L.aboutSubtitle = "by FEDOROV";
    L.aboutDescription = toStr(prop(ao, "description"));
    if (auto* specs = prop(ao, "specs").getArray())
        for (int i = 0; i < juce::jmin(2, specs->size()); ++i)
            L.aboutSpecs[static_cast<std::size_t>(i)] = toStr((*specs)[i]);
    L.aboutFooter = toStr(prop(ao, "footer"));
    L.aboutCloseLabel = toStr(prop(ao, "close_label"));
    if (L.aboutCloseLabel.isEmpty()) L.aboutCloseLabel = "Close";
    L.aboutSoundHeading = toStr(prop(ao, "sound_heading"));
    L.aboutAestheticHeading = toStr(prop(ao, "aesthetic_heading"));
    L.aboutAestheticText = toStr(prop(ao, "aesthetic_text"));
    L.aboutSoundHeadingRect = rectFromArray(prop(ao, "sound_heading_rect"));
    L.aboutAestheticHeadingRect = rectFromArray(prop(ao, "aesthetic_heading_rect"));
    L.aboutAestheticTextRect = rectFromArray(prop(ao, "aesthetic_text_rect"));
    if (auto* entries = prop(ao, "sound_entries").getArray())
    {
        for (int i = 0; i < juce::jmin(3, entries->size()); ++i)
        {
            const auto& e = (*entries)[i];
            L.aboutSoundTitles[static_cast<std::size_t>(i)] = toStr(prop(e, "title"));
            L.aboutSoundBodies[static_cast<std::size_t>(i)] = toStr(prop(e, "body"));
        }
    }
    if (auto* str = prop(ao, "sound_title_rects").getArray())
        for (int i = 0; i < juce::jmin(3, str->size()); ++i)
            L.aboutSoundTitleRects[static_cast<std::size_t>(i)] = rectFromArray((*str)[i]);
    if (auto* sbr = prop(ao, "sound_body_rects").getArray())
        for (int i = 0; i < juce::jmin(3, sbr->size()); ++i)
            L.aboutSoundBodyRects[static_cast<std::size_t>(i)] = rectFromArray((*sbr)[i]);
    if (auto* info = prop(ao, "info").getArray())
        for (const auto& line : *info)
            L.aboutLines.add(toStr(line));

    // Advanced drawer layout (5 tabs, 36 controls, astrolabe and MIDI map panels).
    const auto drawer = prop(adv, "drawer");
    L.advanced.drawerRect = rectFromArray(prop(drawer, "rect"));
    L.advanced.topY = toFloat(prop(drawer, "top_y"), 360.0f);
    L.advanced.slideMs = juce::jmax(1, static_cast<int>(toFloat(prop(drawer, "slide_ms"), 170.0f)));
    L.advanced.contentRect = rectFromArray(prop(adv, "content_rect"));
    const auto tabRow = prop(adv, "tab_row");
    L.advanced.separatorY = toFloat(prop(tabRow, "separator_y"), 399.0f);
    if (auto* tabs = prop(adv, "tabs").getArray())
    {
        for (int i = 0; i < juce::jmin(5, tabs->size()); ++i)
        {
            const auto& t = (*tabs)[i];
            auto& dst = L.advanced.tabs[static_cast<std::size_t>(i)];
            dst.id = toStr(prop(t, "id"));
            dst.title = toStr(prop(t, "title"));
            dst.rightPanel = toStr(prop(t, "right_panel"));
            dst.index = static_cast<int>(toFloat(prop(t, "index"), static_cast<float>(i)));
            dst.rect = rectFromArray(prop(t, "rect"));
            dst.labelRect = rectFromArray(prop(t, "label_rect"));
            dst.centerX = toFloat(prop(t, "center_x"), dst.rect.x + dst.rect.w * 0.5f);
            if (auto* spot = prop(t, "spotlight_controls").getArray())
                for (const auto& s : *spot)
                    dst.spotlightControls.add(toStr(s));
        }
    }
    if (auto* ctrls = prop(adv, "controls").getArray())
    {
        for (int i = 0; i < juce::jmin(36, ctrls->size()); ++i)
        {
            const auto& c = (*ctrls)[i];
            auto& dst = L.advanced.controls[static_cast<std::size_t>(i)];
            dst.id = toStr(prop(c, "id"));
            dst.displayName = toStr(prop(c, "display_name"));
            dst.type = toStr(prop(c, "type"));
            dst.skew = toStr(prop(c, "skew"));
            if (auto* ch = prop(c, "choices").getArray())
                for (const auto& x : *ch)
                    dst.choices.add(toStr(x));
            dst.minValue = toFloat(prop(c, "min"), 0.0f);
            dst.maxValue = toFloat(prop(c, "max"), 1.0f);
            dst.defaultValue = toFloat(prop(c, "default_value"), 0.0f);
            dst.logarithmic = toFloat(prop(c, "log"), 0.0f) > 0.5f;
            dst.tabIndex = static_cast<int>(toFloat(prop(c, "tab_index"), 0.0f));
            dst.paramIndex = findParamIndex(dst.id.toRawUTF8());
            dst.center = pointFromArray(prop(c, "center"));
            dst.knobRadius = toFloat(prop(c, "knob_radius"), 20.0f);
            dst.labelRect = rectFromArray(prop(c, "label_rect"));
            dst.valueRect = rectFromArray(prop(c, "value_rect"));
            ++L.advanced.controlCount;
        }
    }
    const auto rp = prop(adv, "right_panel");
    L.advanced.rightPanelRect = rectFromArray(prop(rp, "rect"));
    const auto ca = prop(rp, "chroma_astrolabe");
    L.advanced.astroTitleRect = rectFromArray(prop(ca, "title_rect"));
    L.advanced.astroGlassRect = rectFromArray(prop(ca, "glass_rect"));
    L.advanced.astroCenter = pointFromArray(prop(ca, "compass_center"));
    L.advanced.astroCompassRadius = toFloat(prop(ca, "compass_radius"), 84.0f);
    L.advanced.astroCompassInnerRadius = toFloat(prop(ca, "compass_inner_radius"), 66.0f);
    L.advanced.astroNoteRingRadius = toFloat(prop(ca, "note_ring_radius"), 75.0f);
    L.advanced.astroNoteMedallionRadius = toFloat(prop(ca, "note_medallion_radius"), 9.0f);
    L.advanced.astroHubRadius = toFloat(prop(ca, "hub_radius"), 30.0f);
    if (auto* notes = prop(ca, "notes").getArray())
        for (int i = 0; i < juce::jmin(12, notes->size()); ++i)
            L.advanced.astroNotes[static_cast<std::size_t>(i)] = toStr((*notes)[i]);
    L.advanced.astroEntropyRect = rectFromArray(prop(ca, "entropy_rect"));
    L.advanced.astroKeyLockRect = rectFromArray(prop(ca, "key_lock_rect"));
    L.advanced.astroDamperRect = rectFromArray(prop(ca, "damper_rect"));
    const auto mm = prop(rp, "midi_cc_learn_map");
    L.advanced.midiTitleRect = rectFromArray(prop(mm, "title_rect"));
    L.advanced.midiTableRect = rectFromArray(prop(mm, "table_rect"));
    L.advanced.midiHeaderRect = rectFromArray(prop(mm, "header_rect"));
    if (L.advanced.midiHeaderRect.w <= 0.0f || L.advanced.midiHeaderRect.h <= 0.0f)
        L.advanced.midiHeaderRect = { L.advanced.midiTableRect.x,
                                      L.advanced.midiTableRect.y + 7.0f,
                                      L.advanced.midiTableRect.w, 16.0f };
    L.advanced.midiClearSelectedRect = rectFromArray(prop(mm, "clear_selected_rect"));
    L.advanced.midiClearAllRect = rectFromArray(prop(mm, "clear_all_rect"));
    L.advanced.midiHintRect = rectFromArray(prop(mm, "hint_rect"));
    if (auto* cx = prop(mm, "column_x").getArray())
        for (int i = 0; i < juce::jmin(3, cx->size()); ++i)
            L.advanced.midiColumnX[static_cast<std::size_t>(i)] =
                toFloat((*cx)[i], L.advanced.midiColumnX[static_cast<std::size_t>(i)]);
    L.advanced.midiRowHeight = toFloat(prop(mm, "row_height"), 18.0f);
    L.advanced.midiVisibleRows = static_cast<int>(toFloat(prop(mm, "visible_rows"), 8.0f));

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
