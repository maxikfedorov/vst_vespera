// VESPERA headless UI snapshot renderer (numeric audit, no vision).
#include <juce_gui_basics/juce_gui_basics.h>

#include "plugin_editor.h"
#include "plugin_processor.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <fstream>
#include <iostream>
#include <memory>
#include <string>
#include <vector>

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

int main(int argc, char** argv)
{
    std::string outPath = "vespera_ui_snapshot.png";
    std::string jsonPath;
    std::string suiteDir;
    std::string prefix = "ui_5b1";
    bool perfBench = false;
    bool hidpiParityTest = false;
    std::string hidpiDir;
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
        else if (a == "--hidpi-parity-test")
            hidpiParityTest = true;
        else if (a == "--hidpi-dir" && i + 1 < argc)
            hidpiDir = argv[++i];
        else if (a == "--help" || a == "-h")
        {
            std::cout << "vespera_ui_snapshot [--out file.png] [--json file.json] "
                         "[--suite-dir dir] [--prefix ui_5b1] [--perf-bench] "
                         "[--hidpi-parity-test] [--hidpi-dir dir]" << std::endl;
            return 0;
        }
    }

    juce::ScopedJuceInitialiser_GUI juceInit;
    vespera::VesperaAudioProcessor processor;
    processor.prepareToPlay(48000.0, 512);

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
    root->setProperty("status_utf8", juce::String::fromUTF8("VESPERA v0.5.2 \xC2\xB7 48 APVTS \xC2\xB7 Stereo"));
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
        editor->closeAboutForTest();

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
