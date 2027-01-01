#pragma once

#include <juce_gui_basics/juce_gui_basics.h>

#include <array>

namespace vespera
{
struct UiPoint
{
    float x = 0.0f;
    float y = 0.0f;
    operator juce::Point<float>() const noexcept { return { x, y }; }
};

struct UiRect
{
    float x = 0.0f;
    float y = 0.0f;
    float w = 0.0f;
    float h = 0.0f;

    juce::Rectangle<float> toFloat() const noexcept { return { x, y, w, h }; }
    bool contains(float px, float py) const noexcept
    {
        return px >= x && py >= y && px <= x + w && py <= y + h;
    }
};

struct UiKnobSpec
{
    juce::String id;
    juce::String label;
    UiPoint center;
    float diameter = 48.0f;
};

struct UiVoicingPoint
{
    juce::String name;
    UiPoint canvasPoint;
    float angleDegFromTop = 0.0f;
    UiRect labelRect;
};

struct UiLedSpec
{
    juce::String name;
    UiPoint center;
    float diameter = 26.0f;
    juce::Colour color;
};

struct UiFootswitchSpec
{
    juce::String name;
    juce::String param;
    UiPoint center;
    float diameter = 46.67f;
};

struct UiIconSpec
{
    juce::String id;
    juce::String label;
    UiPoint center;
    UiRect bbox;
    UiRect clickZone;
};

struct UiDbTick
{
    float db = 0.0f;
    float y = 0.0f;
};

struct UiAdvancedControl
{
    juce::String id;
    juce::String displayName;
    juce::String type;
    juce::String skew;
    juce::StringArray choices;
    float minValue = 0.0f;
    float maxValue = 1.0f;
    float defaultValue = 0.0f;
    bool logarithmic = false;
    int tabIndex = 0;
    int paramIndex = -1;
    UiPoint center;
    float knobRadius = 20.0f;
    UiRect labelRect;
    UiRect valueRect;
};

struct UiAdvancedTab
{
    juce::String id;
    juce::String title;
    juce::String rightPanel;
    int index = 0;
    UiRect rect;
    UiRect labelRect;
    float centerX = 0.0f;
    juce::StringArray spotlightControls;
};

struct UiAdvancedLayout
{
    UiRect drawerRect { 0.0f, 360.0f, 960.0f, 360.0f };
    float topY = 360.0f;
    int slideMs = 170;
    float separatorY = 399.0f;
    std::array<UiAdvancedTab, 5> tabs;
    std::array<UiAdvancedControl, 36> controls;
    int controlCount = 0;
    UiRect contentRect;

    UiRect astroTitleRect;
    UiRect astroGlassRect;
    UiPoint astroCenter { 766.0f, 524.0f };
    float astroCompassRadius = 84.0f;
    float astroCompassInnerRadius = 66.0f;
    float astroNoteRingRadius = 75.0f;
    float astroNoteMedallionRadius = 9.0f;
    float astroHubRadius = 30.0f;
    std::array<juce::String, 12> astroNotes;
    UiRect astroEntropyRect;
    UiRect astroKeyLockRect;
    UiRect astroDamperRect;

    UiRect midiTitleRect;
    UiRect midiTableRect;
    UiRect midiHeaderRect;
    UiRect midiClearSelectedRect;
    UiRect midiClearAllRect;
    UiRect midiHintRect;
    std::array<float, 3> midiColumnX { 610.0f, 662.0f, 858.0f };
    float midiRowHeight = 18.0f;
    int midiVisibleRows = 8;

    UiRect rightPanelRect { 598.0f, 432.0f, 336.0f, 252.0f };
};

struct UiLayout
{
    float canvasW = 960.0f;
    float canvasH = 720.0f;

    UiRect pedalRect;
    std::array<juce::String, 5> plateAssets;
    juce::String alphaAsset;
    juce::String consoleAsset;

    std::array<UiKnobSpec, 6> mainKnobs;
    UiPoint harmonyCenter;
    UiRect harmonyDrawRect;
    juce::StringArray harmonyLabels;

    UiPoint voicingCenter;
    float voicingDiameter = 44.0f;
    std::array<UiVoicingPoint, 3> voicing;
    UiRect harmonyHighlightRect { 294.0f, 326.0f, 54.0f, 60.0f };
    std::array<UiRect, 3> harmonyWordRects;

    std::array<UiFootswitchSpec, 2> footswitches;
    std::array<UiLedSpec, 2> leds;

    UiRect aboutBBox;
    UiRect aboutHoverRect { 31.0f, 42.0f, 157.0f, 45.0f };
    UiRect capsuleOuter;
    UiRect capsuleInner;
    UiRect capsuleText;
    UiPoint leftArrow;
    UiPoint rightArrow;
    std::array<UiIconSpec, 4> topIcons; // save, undo, redo, gear
    UiPoint abCenter;
    UiRect abRect;
    float abDrawSize = 42.0f;
    UiRect abCopyBBox;
    UiRect abCopyClick;
    UiPoint abCopyCenter;

    UiRect meterInFrame;
    UiRect meterOutFrame;
    std::array<UiRect, 2> groovesIn;  // L, R
    std::array<UiRect, 2> groovesOut; // L, R
    std::array<UiDbTick, 6> dbTicks;

    UiPoint mixCenter;
    UiPoint outCenter;
    float jackKnobDiameter = 44.0f;
    UiPoint mixLockCenter;
    UiRect mixLockClick;
    UiRect mixLockBBox;

    UiRect advancedBBox;
    UiRect advancedTextRect;
    UiRect advancedGlowRect { 423.0f, 680.0f, 116.0f, 40.0f };
    std::array<UiPoint, 4> advancedPoly;

    UiRect presetBrowserRect { 260.0f, 92.0f, 440.0f, 340.0f };
    float presetBrowserLeftWidth = 148.0f;
    UiRect settingsPopoverRect { 668.0f, 92.0f, 246.0f, 344.0f };

    UiRect aboutPanel;
    UiRect aboutTitleRect;
    UiRect aboutSubtitleRect;
    UiRect aboutDividerRect;
    UiRect aboutDescriptionRect;
    std::array<UiRect, 2> aboutSpecRects;
    UiRect aboutFooterRect;
    UiRect aboutBodyRect;
    UiRect aboutCloseRect;
    UiRect aboutSoundHeadingRect;
    std::array<UiRect, 3> aboutSoundTitleRects;
    std::array<UiRect, 3> aboutSoundBodyRects;
    UiRect aboutAestheticHeadingRect;
    UiRect aboutAestheticTextRect;
    juce::String aboutTitle;
    juce::String aboutSubtitle;
    juce::String aboutDescription;
    std::array<juce::String, 2> aboutSpecs;
    juce::String aboutFooter;
    juce::String aboutCloseLabel;
    juce::String aboutSoundHeading;
    std::array<juce::String, 3> aboutSoundTitles;
    std::array<juce::String, 3> aboutSoundBodies;
    juce::String aboutAestheticHeading;
    juce::String aboutAestheticText;
    juce::String aboutCurrentVersion;
    juce::String aboutTargetVersion;
    juce::StringArray aboutLines;

    UiAdvancedLayout advanced;

    juce::Colour obsidian { 0xFF151311 };
    juce::Colour graphite { 0xFF1E1B18 };
    juce::Colour brass { 0xFFC2A878 };
    juce::Colour brassDark { 0xFF8C6A3F };
    juce::Colour ivory { 0xFFE0D3B9 };
    juce::Colour honey { 0xFFE9B872 };
    juce::Colour champagne { 0xFFF2E3C2 };
    juce::Colour meterGold { 0xFFF4D09A };
};

UiLayout loadUiLayoutFromBinary();
float meterDbToY(const UiLayout& layout, float db) noexcept;
} // namespace vespera
