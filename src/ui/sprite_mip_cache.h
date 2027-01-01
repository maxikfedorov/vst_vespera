#pragma once

#include <juce_gui_basics/juce_gui_basics.h>

#include <array>

namespace vespera
{
struct UiLayout;

/** Synchronous image cache for every embedded UI asset.
    All BinaryData PNG/JPEG assets are decoded before the first paint(); no
    file or image decoding happens in paint().  Pedal plates are pre-composited
    with the shared cleaned alpha mask into ARGB images.
*/
class SpriteMipCache
{
public:
    SpriteMipCache();

    /** Rebuilds exact 1:1 physical-pixel plates and knob mips for the viewport. */
    void prepareViewport(const UiLayout& layout, int viewW, int viewH, float dpiScale);
    /** Rebuilds the viewport cache lazily when size or physical DPI scale changed. */
    void ensureViewport(const UiLayout& layout, int viewW, int viewH, float dpiScale);

    float cachedDpiScale() const noexcept { return cachedDpiScale_; }
    int cachedViewportWidth() const noexcept { return cachedViewW_; }
    int cachedViewportHeight() const noexcept { return cachedViewH_; }
    void setViewportCacheDisabledForTest(bool disabled);

    const juce::Image& consolePlate() const noexcept { return consolePlate_; }
    const juce::Image& pedalPlate(int stage) const noexcept
    {
        return pedalPlates_[static_cast<std::size_t>(juce::jlimit(0, 4, stage))];
    }
    const juce::Image& consolePlateScaled() const noexcept { return consolePlateScaled_; }
    const juce::Image& pedalComposite(int stage) const noexcept
    {
        return pedalComposites_[static_cast<std::size_t>(juce::jlimit(0, 4, stage))];
    }
    const juce::Rectangle<int>& pedalScaledRect() const noexcept { return pedalScaledRect_; }
    const juce::Rectangle<int>& pedalGlowDirtyRect() const noexcept { return pedalGlowDirtyRect_; }
    const juce::Image& knobPedal() const noexcept { return knobPedal_; }
    const juce::Image& knobBrass() const noexcept { return knobBrass_; }
    const juce::Image& knobPedalMip() const noexcept
    {
        return knobPedalMip_.isValid() ? knobPedalMip_ : knobPedal_;
    }
    const juce::Image& knobBrassMip() const noexcept
    {
        return knobBrassMip_.isValid() ? knobBrassMip_ : knobBrass_;
    }
    const juce::Image& pedalShadow() const noexcept { return pedalShadow_; }
    const juce::Image& knobPedalShadow() const noexcept { return knobPedalShadow_; }
    const juce::Image& knobBrassShadow() const noexcept { return knobBrassShadow_; }
    const juce::Image& advancedWordGlow() const noexcept { return advancedWordGlow_; }
    const juce::Image& advancedWordMask() const noexcept { return advancedWordMask_; }
    const juce::Image& fedorovLogoGlow() const noexcept { return fedorovLogoGlow_; }
    const juce::Image& fedorovLogoMask() const noexcept { return fedorovLogoMask_; }
    const juce::Image& harmonyLabelsAtlas() const noexcept { return harmonyLabelsAtlas_; }
    bool shadowsEnabled() const noexcept { return shadowRenderEnabled_; }
    void setShadowRenderEnabledForTest(bool enabled) noexcept { shadowRenderEnabled_ = enabled; }
    bool hasViewportCache() const noexcept { return consolePlateScaled_.isValid(); }
    const juce::Image& harmonyAtlas() const noexcept { return harmonyAtlas_; }
    const juce::Image& voicingHighlightAtlas() const noexcept { return voicingHighlightAtlas_; }
    const juce::Image& abAtlas() const noexcept { return abAtlas_; }
    const juce::Image& fsButton() const noexcept { return fsButton_; }
    const juce::Image& icon(const juce::String& id) const noexcept;

    int decodedImageCount() const noexcept { return decodedCount_; }
    bool isReady() const noexcept { return ready_; }

    static juce::String presetsJsonText();

private:
    juce::Image consolePlate_;
    std::array<juce::Image, 5> pedalPlates_;
    juce::Image consolePlateScaled_;
    std::array<juce::Image, 5> pedalComposites_;
    juce::Rectangle<int> pedalScaledRect_;
    juce::Rectangle<int> pedalGlowDirtyRect_;
    juce::Image knobPedal_;
    juce::Image knobBrass_;
    juce::Image knobPedalMip_;
    juce::Image knobBrassMip_;
    juce::Image pedalShadow_;
    juce::Image knobPedalShadow_;
    juce::Image knobBrassShadow_;
    juce::Image iconCopy_;
    juce::Image advancedWordGlow_;
    juce::Image advancedWordMask_;
    juce::Image fedorovLogoGlow_;
    juce::Image fedorovLogoMask_;
    juce::Image harmonyLabelsAtlas_;
    juce::Image harmonyAtlas_;
    juce::Image voicingHighlightAtlas_;
    juce::Image abAtlas_;
    juce::Image fsButton_;
    juce::Image iconUndo_;
    juce::Image iconRedo_;
    juce::Image iconSave_;
    juce::Image iconGear_;
    juce::Image iconMixLock_;
    juce::Image iconLockClosed_;
    juce::Image iconLockOpen_;
    int decodedCount_ = 0;
    bool ready_ = false;
    float cachedDpiScale_ = 0.0f;
    int cachedViewW_ = 0;
    int cachedViewH_ = 0;
    bool disableViewportCache_ = false;
    bool shadowRenderEnabled_ = true;
};

/** Draws an image with the VESPERA sprite hygiene contract:
    ScopedSaveState + opaque white colour + opacity 1 + high-resampling quality.
*/
void drawSprite(juce::Graphics& g, const juce::Image& image, juce::Rectangle<float> dest);
void drawSpriteAlpha(juce::Graphics& g, const juce::Image& image,
                     juce::Rectangle<float> dest, float opacity);
void drawSpriteRotated(juce::Graphics& g, const juce::Image& image,
                       juce::Rectangle<float> dest, float angleRadians);
void drawSpriteRotatedFast(juce::Graphics& g, const juce::Image& image,
                           juce::Rectangle<float> dest, float angleRadians);
void drawSpriteCentred(juce::Graphics& g, const juce::Image& image,
                       juce::Rectangle<float> area, float opacity = 1.0f);
} // namespace vespera
