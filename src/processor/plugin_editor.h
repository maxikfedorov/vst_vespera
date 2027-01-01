#pragma once

#include <juce_audio_processors/juce_audio_processors.h>

#include "preset_manager.h"
#include "advanced_drawer.h"
#include "sprite_mip_cache.h"
#include "ui_layout.h"
#include "vespera_console_ui.h"
#include "vespera_look_and_feel.h"

#include <memory>
#include <vector>

namespace vespera
{
class VesperaAudioProcessor;

class VesperaAudioProcessorEditor : public juce::AudioProcessorEditor,
                                    private juce::Timer,
                                    private juce::AsyncUpdater,
                                    private juce::AudioProcessorValueTreeState::Listener
{
public:
    explicit VesperaAudioProcessorEditor(VesperaAudioProcessor& processor);
    ~VesperaAudioProcessorEditor() override;

    void paint(juce::Graphics& g) override;
    void resized() override;
    void mouseDown(const juce::MouseEvent& e) override;

    PresetManager& presetManager() noexcept { return presetManager_; }
    const UiLayout& uiLayout() const noexcept { return layout_; }
    const SpriteMipCache& spriteCache() const noexcept { return cache_; }
    SpriteMipCache& spriteCacheForTest() noexcept { return cache_; }

    // Numeric audit / snapshot hooks (no file or modal dependencies).
    void applyUiScale(int percent);
    void setSnapshotPreview(bool active, float stage, float inL, float inR,
                            float outL, float outR);
    void clearSnapshotPreview();
    void toggleAbSlotForTest() { toggleAbSlot(); }
    void copyActiveAbSlotForTest() { copyActiveAbSlotToInactive(); }
    void openAboutForTest() { showAboutOverlay(); }
    void closeAboutForTest() { hideAboutOverlay(); }
    bool isAboutOpenForTest() const noexcept { return aboutOverlay_.isVisible(); }
    void showSavePresetOverlayForTest() { showSavePresetOverlay(); }
    void hideSavePresetOverlayForTest() { hideSavePresetOverlay(); }
    bool isSavePresetOverlayOpenForTest() const noexcept { return savePresetOverlay_.isVisible(); }
    SavePresetOverlay& savePresetOverlayForTest() noexcept { return savePresetOverlay_; }
    void openPresetBrowserForTest() { showPresetBrowser(); }
    void closePresetBrowserForTest() { hidePresetBrowser(); }
    bool isPresetBrowserOpenForTest() const noexcept { return presetBrowser_.isVisible(); }
    PresetBrowserPopover& presetBrowserForTest() noexcept { return presetBrowser_; }
    void openSettingsPopoverForTest() { showSettingsPopover(); }
    void closeSettingsPopoverForTest() { hideSettingsPopover(); }
    bool isSettingsPopoverOpenForTest() const noexcept { return settingsPopover_.isVisible(); }
    SettingsPopover& settingsPopoverForTest() noexcept { return settingsPopover_; }
    juce::String aboutTextForTest() const { return aboutOverlay_.textForTest(); }
    void setShadowsEnabledForTest(bool enabled);
    bool isUiTimerRunningForTest() const noexcept { return timerRunning_; }
    int paintCountForTest() const noexcept { return paintCount_; }
    bool auditIdleStopsTimerForTest();
    int idleRepaintCountForTest() const noexcept { return idleRepaintCount_; }
    AdvancedDrawer& advancedDrawerForTest() noexcept { return advancedDrawer_; }
    ChromaAstrolabe& astrolabeForTest() noexcept { return advancedDrawer_.astrolabeForTest(); }
    MidiCcMapPanel& midiPanelForTest() noexcept { return advancedDrawer_.midiPanelForTest(); }
    SpotlightOverlay& spotlightForTest() noexcept { return spotlightOverlay_; }
    void openDrawerForTest(int tab) { advancedDrawer_.openInstantForTest(tab); }
    void closeDrawerForTest() { advancedDrawer_.closeInstantForTest(); }
    int windowWidthForTest() const noexcept { return getWidth(); }
    int windowHeightForTest() const noexcept { return getHeight(); }
    PedalFaceplate& pedalFaceplateForTest() noexcept { return pedalFaceplate_; }
    LedSegmentMeter& meterInForTest() noexcept { return meterIn_; }
    LedSegmentMeter& meterOutForTest() noexcept { return meterOut_; }
    PedalControls& pedalControlsForTest() noexcept { return pedalControls_; }
    BottomConsoleBar& bottomBarForTest() noexcept { return bottomBar_; }
    TopConsoleBar& topBarForTest() noexcept { return topBar_; }
    const std::vector<juce::Rectangle<int>>& lastSlideDirtyRectsForTest() const noexcept
    {
        return lastSlideDirtyRects_;
    }
    void clearSlideDirtyAuditForTest() { lastSlideDirtyRects_.clear(); }
    void perfFlushAsyncForTest() { handleAsyncUpdate(); }

private:
    void timerCallback() override;
    void handleAsyncUpdate() override;
    void parameterChanged(const juce::String& parameterID, float newValue) override;

    void onTimerTick();
    void wakeTimer();
    void stopIdleTimer();
    void refreshUiState();
    void showAboutOverlay();
    void hideAboutOverlay();
    void showPresetBrowser();
    void hidePresetBrowser();
    void togglePresetBrowser();
    void showSettingsPopover();
    void hideSettingsPopover();
    void toggleSettingsPopover();
    void showSavePresetOverlay();
    void hideSavePresetOverlay();
    void applyShadowsEnabled(bool enabled);
    void toggleAbSlot();
    void copyActiveAbSlotToInactive();
    void saveCurrentPresetAsUser();
    void showParameterContextMenu(int paramIndex, juce::Component* target,
                                  juce::Rectangle<int> localRect);
    void resetParameterToDefault(int paramIndex);
    float rawParam(const char* id) const noexcept;
    float computeTargetStage(float dtSeconds, bool& breathing) const;

    VesperaLookAndFeel lookAndFeel_;
    VesperaAudioProcessor& processor_;
    UiLayout layout_;
    SpriteMipCache cache_;
    PresetManager presetManager_;
    ConsoleBackground background_;
    PedalFaceplate pedalFaceplate_;
    LedSegmentMeter meterIn_;
    LedSegmentMeter meterOut_;
    TopConsoleBar topBar_;
    PedalControls pedalControls_;
    BottomConsoleBar bottomBar_;
    SpotlightOverlay spotlightOverlay_;
    AdvancedDrawer advancedDrawer_;
    AboutOverlay aboutOverlay_;
    SavePresetOverlay savePresetOverlay_;
    PresetBrowserPopover presetBrowser_;
    SettingsPopover settingsPopover_;
    std::unique_ptr<juce::TooltipWindow> tooltipWindow_;

    bool timerRunning_ = false;
    double lastTickMs_ = 0.0;
    float stagePos_ = 0.0f;
    float chamberLed_ = 0.0f;
    float aetherLed_ = 0.0f;
    float breathPhase_ = 0.0f;
    bool forcedPreview_ = false;
    bool forcedIdleForTest_ = false;
    float previewStage_ = 0.0f;
    int paintCount_ = 0;
    int idleRepaintCount_ = 0;
    std::vector<juce::Rectangle<int>> lastSlideDirtyRects_;
    bool slideSessionActive_ = false;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(VesperaAudioProcessorEditor)
};
} // namespace vespera
