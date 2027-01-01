#include "plugin_editor.h"

#include "plugin_processor.h"

#include <cmath>

namespace vespera
{
namespace
{
constexpr int kAllowedScales[] = { 85, 100, 115, 130, 150 };
bool isAllowedScale(int p) noexcept
{
    for (int s : kAllowedScales)
        if (s == p)
            return true;
    return false;
}
} // namespace

VesperaAudioProcessorEditor::VesperaAudioProcessorEditor(VesperaAudioProcessor& processor)
    : juce::AudioProcessorEditor(processor)
    , processor_(processor)
    , layout_(loadUiLayoutFromBinary())
    , cache_()
    , presetManager_(processor, processor.parameters(), processor.undoManager())
    , background_(cache_, layout_)
    , pedalFaceplate_(cache_, layout_)
    , meterIn_(layout_, false)
    , meterOut_(layout_, true)
    , topBar_(cache_, layout_, processor)
    , pedalControls_(cache_, layout_, processor.parameters(), processor)
    , bottomBar_(cache_, layout_, processor.parameters(), processor)
    , spotlightOverlay_(layout_)
    , advancedDrawer_(cache_, layout_, processor.parameters(), processor)
    , aboutOverlay_(layout_)
    , savePresetOverlay_(layout_)
    , presetBrowser_(layout_, processor, presetManager_)
    , settingsPopover_(layout_, processor, presetManager_)
{
    setName("VESPERA");
    setOpaque(true);
    setLookAndFeel(&lookAndFeel_);
    setConstrainer(nullptr);
    setResizable(false, false);
    setSize(960, 720);
    jassert(! isResizable());

    addAndMakeVisible(background_);
    addAndMakeVisible(pedalFaceplate_);
    addAndMakeVisible(meterIn_);
    addAndMakeVisible(meterOut_);
    addAndMakeVisible(topBar_);
    addAndMakeVisible(pedalControls_);
    addAndMakeVisible(bottomBar_);
    addAndMakeVisible(spotlightOverlay_);
    spotlightOverlay_.setVisible(false);
    addAndMakeVisible(advancedDrawer_);
    advancedDrawer_.setVisible(false);
    addAndMakeVisible(aboutOverlay_);
    aboutOverlay_.setVisible(false);
    addAndMakeVisible(savePresetOverlay_);
    savePresetOverlay_.setVisible(false);
    addAndMakeVisible(presetBrowser_);
    presetBrowser_.setVisible(false);
    addAndMakeVisible(settingsPopover_);
    settingsPopover_.setVisible(false);

    tooltipWindow_ = std::make_unique<juce::TooltipWindow>(this, 650);
    tooltipWindow_->setOpaque(false);

    topBar_.onAbout = [this] { showAboutOverlay(); };
    topBar_.onPrevious = [this]
    {
        presetManager_.loadPrevious();
        refreshUiState();
        pedalControls_.repaint();
        bottomBar_.repaint();
        wakeTimer();
    };
    topBar_.onNext = [this]
    {
        presetManager_.loadNext();
        refreshUiState();
        pedalControls_.repaint();
        bottomBar_.repaint();
        wakeTimer();
    };
    topBar_.onPresetMenu = [this] { togglePresetBrowser(); };
    topBar_.onSave = [this] { showSavePresetOverlay(); };
    topBar_.onUndo = [this]
    {
        if (processor_.undoManager().canUndo())
            processor_.undoManager().undo();
        refreshUiState();
        pedalControls_.repaint();
        bottomBar_.repaint();
        wakeTimer();
    };
    topBar_.onRedo = [this]
    {
        if (processor_.undoManager().canRedo())
            processor_.undoManager().redo();
        refreshUiState();
        pedalControls_.repaint();
        bottomBar_.repaint();
        wakeTimer();
    };
    topBar_.onGear = [this] { toggleSettingsPopover(); };
    topBar_.onToggleAb = [this] { toggleAbSlot(); };
    topBar_.onAbCopy = [this] { copyActiveAbSlotToInactive(); };
    topBar_.onWake = [this] { wakeTimer(); };
    topBar_.onEmptyClick = [this]
    {
        if (advancedDrawer_.isOpen())
        {
            advancedDrawer_.close();
            wakeTimer();
        }
    };
    topBar_.setReactive(processor_.reactiveArtwork());

    pedalControls_.onWake = [this] { wakeTimer(); };
    pedalControls_.onParamContextMenu = [this](int idx, juce::Component* target,
                                               juce::Rectangle<int> localRect)
    {
        showParameterContextMenu(idx, target, localRect);
    };
    pedalControls_.setReactive(processor_.reactiveArtwork());
    bottomBar_.onWake = [this] { wakeTimer(); };
    bottomBar_.onParamContextMenu = [this](int idx, juce::Component* target,
                                           juce::Rectangle<int> localRect)
    {
        showParameterContextMenu(idx, target, localRect);
    };
    bottomBar_.onAdvancedClicked = [this]
    {
        advancedDrawer_.toggle();
        bottomBar_.setAdvancedPanelOpen(advancedDrawer_.isOpen());
        wakeTimer();
    };
    bottomBar_.setAdvancedPanelOpen(false);

    advancedDrawer_.onWake = [this] { wakeTimer(); };
    advancedDrawer_.onParamContextMenu = [this](int idx, juce::Component* target,
                                                juce::Rectangle<int> localRect)
    {
        showParameterContextMenu(idx, target, localRect);
    };
    advancedDrawer_.onSlideState = [this](float progress, const juce::StringArray& targets,
                                          bool visible)
    {
        spotlightOverlay_.setState(progress, targets, visible);
        spotlightOverlay_.setVisible(visible && progress > 0.001f);
        bottomBar_.setAdvancedPanelOpen(advancedDrawer_.isOpen());
        // On Windows GDI a shrinking/moving child only invalidates its new visible
        // strip; the old top strip and the changing SpotlightOverlay veil must be
        // invalidated on the parent too. During the 10-step (~170 ms) slide we
        // invalidate the whole editor so no stale copy trail can survive.
        const bool nowSliding = advancedDrawer_.isAnimating();
        if (nowSliding || slideSessionActive_)
        {
            repaint();
            lastSlideDirtyRects_.clear();
            lastSlideDirtyRects_.push_back(getLocalBounds());
        }
        slideSessionActive_ = nowSliding;
    };

    aboutOverlay_.onClose = [this] { hideAboutOverlay(); };
    savePresetOverlay_.onCancel = [this] { hideSavePresetOverlay(); };
    savePresetOverlay_.onSave = [this](const juce::String& name)
    {
        if (name.trim().isEmpty())
            return;
        presetManager_.saveUserPreset(name);
        hideSavePresetOverlay();
        refreshUiState();
        pedalControls_.repaint();
        bottomBar_.repaint();
        wakeTimer();
    };

    presetBrowser_.onClose = [this] { hidePresetBrowser(); };
    presetBrowser_.onPresetLoaded = [this](int)
    {
        refreshUiState();
        pedalControls_.repaint();
        bottomBar_.repaint();
        wakeTimer();
    };
    presetBrowser_.onPresetDeleted = [this]
    {
        refreshUiState();
        pedalControls_.repaint();
        bottomBar_.repaint();
        wakeTimer();
    };
    settingsPopover_.onClose = [this] { hideSettingsPopover(); };
    settingsPopover_.onScaleSelected = [this](int scale)
    {
        applyUiScale(scale);
        refreshUiState();
        wakeTimer();
    };
    settingsPopover_.onTooltipsChanged = [this](bool next)
    {
        processor_.setTooltipsEnabled(next);
        if (next)
        {
            tooltipWindow_ = std::make_unique<juce::TooltipWindow>(this, 650);
            tooltipWindow_->setOpaque(false);
        }
        else
        {
            tooltipWindow_.reset();
        }
        settingsPopover_.repaint();
    };
    settingsPopover_.onReactiveChanged = [this](bool next)
    {
        processor_.setReactiveArtwork(next);
        if (! next)
        {
            stagePos_ = 0.0f;
            pedalFaceplate_.setStagePosition(0.0f);
            pedalFaceplate_.repaintTracked(
                cache_.pedalScaledRect().expanded(2)
                    .getIntersection(pedalFaceplate_.getLocalBounds()));
        }
        refreshUiState();
        settingsPopover_.repaint();
    };
    settingsPopover_.onShadowsChanged = [this](bool next)
    {
        applyShadowsEnabled(next);
    };
    settingsPopover_.onMixLockChanged = [this](bool next)
    {
        processor_.setMixLocked(next);
        bottomBar_.repaint();
        settingsPopover_.repaint();
        wakeTimer();
    };
    settingsPopover_.onClearMidi = [this]
    {
        processor_.midiRouter().clearAllMappings();
        advancedDrawer_.refreshMidiPanel();
        settingsPopover_.repaint();
        wakeTimer();
    };
    settingsPopover_.onOpenUserPresets = [this]
    {
        const auto dir = presetManager_.userPresetDirectory();
        dir.createDirectory();
        dir.revealToUser();
    };
    settingsPopover_.onResetInit = [this]
    {
        presetManager_.resetToInit();
        refreshUiState();
        pedalControls_.repaint();
        bottomBar_.repaint();
        wakeTimer();
    };
    settingsPopover_.onAbout = [this]
    {
        hideSettingsPopover();
        showAboutOverlay();
    };

    processor_.setUiWakeCallback([this] { wakeTimer(); });

    for (size_t i = 0; i < kParamCount; ++i)
        processor_.parameters().addParameterListener(kParamSpecs[i].id, this);

    refreshUiState();
    const int savedScale = isAllowedScale(processor_.uiScalePercent())
                               ? processor_.uiScalePercent() : 100;
    if (savedScale != 100)
        applyUiScale(savedScale);
    else
        resized();

    // Idle start: no timer until audio or interaction wakes the UI.
    processor_.setUiTimerActive(false);
    if (processor_.inputPeakDb() > -96.0f || processor_.outputPeakDb() > -96.0f)
        wakeTimer();
}

VesperaAudioProcessorEditor::~VesperaAudioProcessorEditor()
{
    stopTimer();
    cancelPendingUpdate();
    for (size_t i = 0; i < kParamCount; ++i)
        processor_.parameters().removeParameterListener(kParamSpecs[i].id, this);
    processor_.setUiWakeCallback(nullptr);
    processor_.setUiTimerActive(true);
    tooltipWindow_.reset();
    setLookAndFeel(nullptr);
}

void VesperaAudioProcessorEditor::resized()
{
    const auto b = getLocalBounds();
    cache_.prepareViewport(layout_, getWidth(), getHeight(), 1.0f);
    background_.setBounds(b);
    pedalFaceplate_.setBounds(b);
    meterIn_.setBounds(b);
    meterOut_.setBounds(b);
    topBar_.setBounds(b);
    pedalControls_.setBounds(b);
    bottomBar_.setBounds(b);
    spotlightOverlay_.setBounds(b);
    advancedDrawer_.setBounds(b);
    aboutOverlay_.setBounds(b);
    savePresetOverlay_.setBounds(b);
    presetBrowser_.setBounds(b);
    settingsPopover_.setBounds(b);
}

void VesperaAudioProcessorEditor::paint(juce::Graphics& g)
{
    ++paintCount_;
    const float dpiScale = juce::jlimit(
        1.0f, 3.0f, g.getInternalContext().getPhysicalPixelScaleFactor());
    cache_.ensureViewport(layout_, getWidth(), getHeight(), dpiScale);
    g.fillAll(layout_.obsidian);
}

void VesperaAudioProcessorEditor::mouseDown(const juce::MouseEvent&)
{
    wakeTimer();
}

float VesperaAudioProcessorEditor::rawParam(const char* id) const noexcept
{
    if (auto* raw = processor_.parameters().getRawParameterValue(id))
        return raw->load();
    const int idx = findParamIndex(id);
    return idx >= 0 ? kParamSpecs[static_cast<size_t>(idx)].defaultValue : 0.0f;
}

void VesperaAudioProcessorEditor::parameterChanged(const juce::String&, float)
{
    triggerAsyncUpdate();
}

void VesperaAudioProcessorEditor::handleAsyncUpdate()
{
    wakeTimer();
    refreshUiState();
    // During a knob/jack drag the owning control already invalidated its exact
    // dirty rect; only external/automation changes repaint the controls here.
    if (! pedalControls_.isDragging() && ! bottomBar_.isDragging()
        && ! advancedDrawer_.isDragging())
    {
        pedalControls_.repaint();
        bottomBar_.repaint();
    }
    advancedDrawer_.refreshValues();
    advancedDrawer_.refreshMidiPanel();
}

void VesperaAudioProcessorEditor::wakeTimer()
{
    if (! timerRunning_)
    {
        lastTickMs_ = juce::Time::getMillisecondCounterHiRes();
        startTimerHz(60);
        timerRunning_ = true;
        processor_.setUiTimerActive(true);
    }
}

void VesperaAudioProcessorEditor::stopIdleTimer()
{
    if (timerRunning_)
    {
        stopTimer();
        timerRunning_ = false;
        processor_.setUiTimerActive(false);
    }
}

void VesperaAudioProcessorEditor::refreshUiState()
{
    topBar_.setPresetName(processor_.currentPresetName(), processor_.presetDirty());
    topBar_.setUndoRedoState(processor_.undoManager().canUndo(),
                             processor_.undoManager().canRedo());
    topBar_.setAbSlot(processor_.activeAbSlot());
    topBar_.setReactive(processor_.reactiveArtwork());
    pedalControls_.setReactive(processor_.reactiveArtwork());
    pedalControls_.syncHarmonyState();
}

float VesperaAudioProcessorEditor::computeTargetStage(float dtSeconds, bool& breathing) const
{
    breathing = false;
    if (! processor_.reactiveArtwork())
        return 0.0f;
    const float inDb = forcedIdleForTest_ ? -160.0f : processor_.inputPeakDb();
    const float outDb = forcedIdleForTest_ ? -160.0f : processor_.outputPeakDb();
    const float peak = juce::jmax(inDb, outDb);
    if (peak < -72.0f)
        return 0.0f;
    const float audio = juce::jlimit(0.0f, 1.0f, (peak + 54.0f) / 48.0f);
    const bool chamberOn = rawParam("CORE_CHAMBER_ON") >= 0.5f;
    const bool aetherOn = rawParam("CORE_AETHER_ON") >= 0.5f;
    const float strings = rawParam("CORE_STRINGS") / 100.0f;
    const float chamber = rawParam("CORE_CHAMBER") / 100.0f;
    const float pedal = rawParam("CORE_PEDAL") / 100.0f;
    const float activeBase = (chamberOn ? 0.35f : 0.0f) + (aetherOn ? 0.35f : 0.0f)
                             + strings * 0.15f + chamber * 0.10f + pedal * 0.05f;
    float e = juce::jlimit(0.0f, 1.0f, activeBase * (0.55f + 0.45f * audio) + audio * 0.25f);
    float stage = e * 4.0f;
    const bool lock = juce::roundToInt(rawParam("CORE_HARMONY")) == 2
                      || (juce::roundToInt(rawParam("ADV_AETHER_LATCH")) == 1 && aetherOn);
    if (lock && ! forcedIdleForTest_)
    {
        breathing = true;
        const float phase = std::sin(breathPhase_ * 2.0f * 3.14159265f * 0.25f);
        stage = juce::jlimit(0.0f, 4.0f, stage + 0.28f * (0.5f + 0.5f * phase));
    }
    juce::ignoreUnused(dtSeconds);
    return stage;
}

void VesperaAudioProcessorEditor::onTimerTick()
{
    const double now = juce::Time::getMillisecondCounterHiRes();
    const float dt = static_cast<float>(juce::jlimit(0.001, 0.25, (now - lastTickMs_) / 1000.0));
    lastTickMs_ = now;

    if (forcedPreview_)
    {
        stopIdleTimer();
        return;
    }

    const float inL = forcedIdleForTest_ ? -160.0f : processor_.inputPeakLdb();
    const float inR = forcedIdleForTest_ ? -160.0f : processor_.inputPeakRdb();
    const float outL = forcedIdleForTest_ ? -160.0f : processor_.outputPeakLdb();
    const float outR = forcedIdleForTest_ ? -160.0f : processor_.outputPeakRdb();

    bool repainted = false;
    if (meterIn_.updateLevelsAndDirty(inL, inR, dt))
    {
        meterIn_.repaintLastDirty();
        repainted = true;
    }
    if (meterOut_.updateLevelsAndDirty(outL, outR, dt))
    {
        meterOut_.repaintLastDirty();
        repainted = true;
    }

    bool breathing = false;
    const float targetStage = computeTargetStage(dt, breathing);
    if (breathing)
        breathPhase_ += dt;
    const float prevStage = stagePos_;
    const float alpha = 1.0f - std::exp(-dt / 0.08f);
    stagePos_ += (targetStage - stagePos_) * alpha;
    if (std::abs(targetStage - stagePos_) < 0.0015f)
        stagePos_ = targetStage;
    if (std::abs(stagePos_ - prevStage) > 0.0005f)
    {
        pedalFaceplate_.setStagePosition(stagePos_);
        const auto pr = cache_.pedalGlowDirtyRect()
                            .getIntersection(pedalFaceplate_.getLocalBounds());
        pedalFaceplate_.repaintTracked(pr);
        repainted = true;
    }

    const bool chamberOn = rawParam("CORE_CHAMBER_ON") >= 0.5f;
    const bool aetherOn = rawParam("CORE_AETHER_ON") >= 0.5f;
    const float ledAlpha = 1.0f - std::exp(-dt / 0.045f);
    const float newChamber = chamberLed_ + ((chamberOn ? 1.0f : 0.0f) - chamberLed_) * ledAlpha;
    const float newAether = aetherLed_ + ((aetherOn ? 1.0f : 0.0f) - aetherLed_) * ledAlpha;
    if (std::abs(newChamber - chamberLed_) > 0.00005f || std::abs(newAether - aetherLed_) > 0.00005f)
    {
        chamberLed_ = std::abs(newChamber - (chamberOn ? 1.0f : 0.0f)) < 0.002f
                          ? (chamberOn ? 1.0f : 0.0f) : newChamber;
        aetherLed_ = std::abs(newAether - (aetherOn ? 1.0f : 0.0f)) < 0.002f
                         ? (aetherOn ? 1.0f : 0.0f) : newAether;
        pedalControls_.setLedBrightness(chamberLed_, aetherLed_);
        pedalControls_.repaint();
        repainted = true;
    }

    const bool astroChanged = advancedDrawer_.tickTelemetry(forcedIdleForTest_);
    const bool midiPanelChanged = advancedDrawer_.tickMidiPanel(forcedIdleForTest_);
    if (astroChanged || midiPanelChanged)
        repainted = true;

    if (forcedIdleForTest_ && repainted)
        ++idleRepaintCount_;

    refreshUiState();
    if (advancedDrawer_.isOpen() && ! forcedIdleForTest_)
        advancedDrawer_.refreshValues();

    const bool pedalAnimating = std::abs(targetStage - stagePos_) > 0.001f || breathing;
    const bool ledAnimating = std::abs((chamberOn ? 1.0f : 0.0f) - chamberLed_) > 0.002f
                              || std::abs((aetherOn ? 1.0f : 0.0f) - aetherLed_) > 0.002f;
    const bool anyActive = ! meterIn_.isSettled() || ! meterOut_.isSettled()
                           || pedalAnimating || ledAnimating
                           || astroChanged || midiPanelChanged;
    if (! anyActive)
        stopIdleTimer();
}

void VesperaAudioProcessorEditor::timerCallback()
{
    onTimerTick();
}

void VesperaAudioProcessorEditor::applyUiScale(int percent)
{
    if (! isAllowedScale(percent))
        percent = 100;
    processor_.setUiScalePercent(percent);
    const int w = (layout_.canvasW > 0.0f)
                      ? juce::roundToInt(layout_.canvasW * static_cast<float>(percent) / 100.0f)
                      : 960;
    const int h = (layout_.canvasH > 0.0f)
                      ? juce::roundToInt(layout_.canvasH * static_cast<float>(percent) / 100.0f)
                      : 720;
    setSize(w, h);
    resized();
    repaint();
}

void VesperaAudioProcessorEditor::setSnapshotPreview(bool active, float stage, float inL,
                                                     float inR, float outL, float outR)
{
    forcedPreview_ = active;
    previewStage_ = stage;
    if (active)
    {
        stopIdleTimer();
        stagePos_ = stage;
        pedalFaceplate_.setStagePosition(stage);
        pedalFaceplate_.repaintTracked(pedalFaceplate_.getLocalBounds());
        pedalFaceplate_.setReactive(true);
        meterIn_.setSnapshotLevels(inL, inR);
        meterOut_.setSnapshotLevels(outL, outR);
        chamberLed_ = rawParam("CORE_CHAMBER_ON") >= 0.5f ? 1.0f : 0.0f;
        aetherLed_ = rawParam("CORE_AETHER_ON") >= 0.5f ? 1.0f : 0.0f;
        pedalControls_.setLedBrightness(chamberLed_, aetherLed_);
        pedalControls_.setReactive(true);
    }
    else
    {
        meterIn_.reset();
        meterOut_.reset();
        stagePos_ = 0.0f;
        pedalFaceplate_.setStagePosition(0.0f);
        pedalFaceplate_.repaintTracked(pedalFaceplate_.getLocalBounds());
        chamberLed_ = 0.0f;
        aetherLed_ = 0.0f;
        pedalControls_.setLedBrightness(0.0f, 0.0f);
    }
    refreshUiState();
    meterIn_.repaint();
    meterOut_.repaint();
    pedalFaceplate_.repaint();
    pedalControls_.repaint();
    topBar_.repaint();
    bottomBar_.repaint();
    repaint();
}

void VesperaAudioProcessorEditor::clearSnapshotPreview()
{
    forcedPreview_ = false;
    refreshUiState();
    repaint();
}

bool VesperaAudioProcessorEditor::auditIdleStopsTimerForTest()
{
    forcedPreview_ = false;
    forcedIdleForTest_ = true;
    idleRepaintCount_ = 0;
    meterIn_.reset();
    meterOut_.reset();
    stagePos_ = 0.0f;
    pedalFaceplate_.setStagePosition(0.0f);
    chamberLed_ = rawParam("CORE_CHAMBER_ON") >= 0.5f ? 1.0f : 0.0f;
    aetherLed_ = rawParam("CORE_AETHER_ON") >= 0.5f ? 1.0f : 0.0f;
    pedalControls_.setLedBrightness(chamberLed_, aetherLed_);
    wakeTimer();
    for (int i = 0; i < 240 && timerRunning_; ++i)
    {
        lastTickMs_ = juce::Time::getMillisecondCounterHiRes() - 16.0;
        onTimerTick();
    }
    const bool stopped = ! timerRunning_;
    forcedIdleForTest_ = false;
    return stopped;
}

void VesperaAudioProcessorEditor::resetParameterToDefault(int paramIndex)
{
    if (paramIndex < 0 || paramIndex >= static_cast<int>(kParamCount))
        return;
    const auto& spec = kParamSpecs[static_cast<std::size_t>(paramIndex)];
    if (auto* p = processor_.parameters().getParameter(spec.id))
    {
        p->beginChangeGesture();
        p->setValueNotifyingHost(p->convertTo0to1(spec.defaultValue));
        p->endChangeGesture();
    }
    refreshUiState();
    pedalControls_.repaint();
    bottomBar_.repaint();
    advancedDrawer_.refreshValues();
    wakeTimer();
}

void VesperaAudioProcessorEditor::showParameterContextMenu(int paramIndex,
                                                           juce::Component* target,
                                                           juce::Rectangle<int> localRect)
{
    if (paramIndex < 0 || paramIndex >= static_cast<int>(kParamCount))
        return;
    const int cc = processor_.midiRouter().mappedCcForParam(paramIndex);
    juce::PopupMenu menu;
    menu.addItem(1, "MIDI Learn (CC)");
    menu.addItem(2, cc >= 0 ? ("Clear MIDI CC (CC " + juce::String(cc) + ")") : "Clear MIDI CC",
                 cc >= 0);
    menu.addSeparator();
    menu.addItem(3, "Reset to Default");
    auto options = VesperaLookAndFeel::menuOptions(this, target, 220);
    if (target != nullptr)
    {
        const auto exact = localRect.isEmpty() ? target->getLocalBounds() : localRect;
        options = options.withTargetScreenArea(target->localAreaToGlobal(exact));
    }
    juce::Component::SafePointer<VesperaAudioProcessorEditor> safe(this);
    menu.showMenuAsync(options,
                       [safe, paramIndex](int result)
                       {
                           if (safe == nullptr || result <= 0)
                               return;
                           if (result == 1)
                               safe->processor_.midiRouter().startLearn(paramIndex);
                           else if (result == 2)
                               safe->processor_.midiRouter().clearMappingForParam(paramIndex);
                           else if (result == 3)
                               safe->resetParameterToDefault(paramIndex);
                           safe->advancedDrawer_.refreshMidiPanel();
                           safe->wakeTimer();
                       });
}

void VesperaAudioProcessorEditor::showAboutOverlay()
{
    hidePresetBrowser();
    hideSettingsPopover();
    hideSavePresetOverlay();
    aboutOverlay_.setVisible(true);
    aboutOverlay_.toFront(true);
    aboutOverlay_.grabKeyboardFocus();
    aboutOverlay_.repaint();
}

void VesperaAudioProcessorEditor::hideAboutOverlay()
{
    aboutOverlay_.setVisible(false);
    repaint();
}

void VesperaAudioProcessorEditor::showPresetBrowser()
{
    hideSettingsPopover();
    hideSavePresetOverlay();
    presetBrowser_.open();
    presetBrowser_.setVisible(true);
    presetBrowser_.toFront(true);
    presetBrowser_.grabKeyboardFocus();
    presetBrowser_.repaint();
    wakeTimer();
}

void VesperaAudioProcessorEditor::hidePresetBrowser()
{
    if (! presetBrowser_.isVisible() && ! presetBrowser_.isOpen())
        return;
    presetBrowser_.close();
    presetBrowser_.setVisible(false);
    repaint();
}

void VesperaAudioProcessorEditor::togglePresetBrowser()
{
    if (presetBrowser_.isVisible())
        hidePresetBrowser();
    else
        showPresetBrowser();
}

void VesperaAudioProcessorEditor::showSettingsPopover()
{
    hidePresetBrowser();
    hideSavePresetOverlay();
    settingsPopover_.open();
    settingsPopover_.setVisible(true);
    settingsPopover_.toFront(true);
    settingsPopover_.grabKeyboardFocus();
    settingsPopover_.repaint();
    wakeTimer();
}

void VesperaAudioProcessorEditor::hideSettingsPopover()
{
    if (! settingsPopover_.isVisible() && ! settingsPopover_.isOpen())
        return;
    settingsPopover_.close();
    settingsPopover_.setVisible(false);
    repaint();
}

void VesperaAudioProcessorEditor::toggleSettingsPopover()
{
    if (settingsPopover_.isVisible())
        hideSettingsPopover();
    else
        showSettingsPopover();
}

void VesperaAudioProcessorEditor::showSavePresetOverlay()
{
    hidePresetBrowser();
    hideSettingsPopover();
    hideAboutOverlay();
    savePresetOverlay_.prepareForShow(presetManager_.suggestName());
    savePresetOverlay_.setVisible(true);
    savePresetOverlay_.toFront(true);
    savePresetOverlay_.grabKeyboardFocus();
    savePresetOverlay_.repaint();
}

void VesperaAudioProcessorEditor::hideSavePresetOverlay()
{
    savePresetOverlay_.setVisible(false);
    repaint();
    wakeTimer();
}

void VesperaAudioProcessorEditor::applyShadowsEnabled(bool enabled)
{
    processor_.setShadowsEnabled(enabled);
    cache_.setShadowRenderEnabledForTest(enabled);
    cache_.prepareViewport(layout_, getWidth(), getHeight(), 1.0f);
    pedalFaceplate_.repaint();
    pedalControls_.repaint();
    bottomBar_.repaint();
    settingsPopover_.repaint();
    repaint();
}

void VesperaAudioProcessorEditor::toggleAbSlot()
{
    const int cur = processor_.activeAbSlot();
    const int other = 1 - cur;
    const auto currentValues = presetManager_.captureCurrentValues();
    processor_.setAbSlotValues(cur, currentValues);
    if (processor_.abSlotValid(other))
        presetManager_.applyValues(processor_.abSlotValues(other), "A/B Compare", true);
    else
        processor_.setAbSlotValues(other, currentValues);
    processor_.setActiveAbSlot(other);
    refreshUiState();
    pedalControls_.repaint();
    bottomBar_.repaint();
    wakeTimer();
}

void VesperaAudioProcessorEditor::copyActiveAbSlotToInactive()
{
    const int cur = processor_.activeAbSlot() == 1 ? 1 : 0;
    const int target = 1 - cur;
    const auto values = presetManager_.captureCurrentValues();
    processor_.setAbSlotValues(cur, values);
    processor_.setAbSlotValues(target, values);
    refreshUiState();
}

void VesperaAudioProcessorEditor::setShadowsEnabledForTest(bool enabled)
{
    applyShadowsEnabled(enabled);
}

void VesperaAudioProcessorEditor::saveCurrentPresetAsUser()
{
    presetManager_.saveCurrentAsUser();
    refreshUiState();
    wakeTimer();
}

} // namespace vespera
