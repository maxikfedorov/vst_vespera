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

    std::array<UiFootswitchSpec, 2> footswitches;
    std::array<UiLedSpec, 2> leds;

    UiRect aboutBBox;
    UiRect capsuleOuter;
    UiRect capsuleInner;
    UiRect capsuleText;
    UiPoint leftArrow;
    UiPoint rightArrow;
    std::array<UiIconSpec, 4> topIcons; // save, undo, redo, gear
    UiPoint abCenter;
    UiRect abRect;
    float abDrawSize = 42.0f;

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
    std::array<UiPoint, 4> advancedPoly;

    UiRect aboutPanel;
    UiRect aboutTitleRect;
    UiRect aboutBodyRect;
    UiRect aboutCloseRect;
    juce::String aboutTitle;
    juce::String aboutSubtitle;
    juce::String aboutCurrentVersion;
    juce::String aboutTargetVersion;
    juce::StringArray aboutLines;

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
