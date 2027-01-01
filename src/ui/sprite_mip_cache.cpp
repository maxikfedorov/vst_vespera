#include "sprite_mip_cache.h"

#include "ui_layout.h"

#include <BinaryData.h>

#include <cmath>

namespace vespera
{
namespace
{
juce::Image loadEmbedded(const char* data, int size)
{
    if (data == nullptr || size <= 0)
        return {};
    return juce::ImageFileFormat::loadFrom(data, static_cast<size_t>(size));
}

juce::Image applyAlphaMask(const juce::Image& rgb, const juce::Image& mask)
{
    if (! rgb.isValid() || ! mask.isValid())
        return {};
    const int w = rgb.getWidth();
    const int h = rgb.getHeight();
    juce::Image out(juce::Image::ARGB, w, h, true);
    const juce::Image::BitmapData src(rgb, juce::Image::BitmapData::readOnly);
    const juce::Image::BitmapData msk(mask, juce::Image::BitmapData::readOnly);
    const juce::Image::BitmapData dst(out, juce::Image::BitmapData::writeOnly);
    const int mw = mask.getWidth();
    const int mh = mask.getHeight();

    for (int y = 0; y < h; ++y)
    {
        const int my = juce::jlimit(0, mh - 1, y * mh / h);
        auto* dstLine = dst.getLinePointer(y);
        for (int x = 0; x < w; ++x)
        {
            const int mx = juce::jlimit(0, mw - 1, x * mw / w);
            const auto c = src.getPixelColour(x, y);
            const auto mc = msk.getPixelColour(mx, my);
            const auto alpha = static_cast<juce::uint8>(mc.getGreen());
            auto* px = reinterpret_cast<juce::PixelARGB*>(dstLine + x * dst.pixelStride);
            px->setARGB(alpha, c.getRed(), c.getGreen(), c.getBlue());
            px->premultiply();
        }
    }
    return out;
}

juce::Image scaleImageHighQuality(const juce::Image& src, int w, int h)
{
    if (! src.isValid() || w <= 0 || h <= 0)
        return {};
    juce::Image dst(juce::Image::ARGB, w, h, true);
    juce::Graphics g(dst);
    g.setImageResamplingQuality(juce::Graphics::highResamplingQuality);
    g.setColour(juce::Colours::white);
    g.setOpacity(1.0f);
    g.drawImage(src, juce::Rectangle<float>(0.0f, 0.0f, static_cast<float>(w),
                                            static_cast<float>(h)),
                juce::RectanglePlacement::stretchToFit, false);
    return dst;
}
} // namespace

SpriteMipCache::SpriteMipCache()
{
    consolePlate_ = loadEmbedded(BinaryData::console_plate_jpg, BinaryData::console_plate_jpgSize);
    if (consolePlate_.isValid())
        ++decodedCount_;

    const juce::Image mask = loadEmbedded(BinaryData::pedal_alpha_mask_png,
                                          BinaryData::pedal_alpha_mask_pngSize);
    if (mask.isValid())
        ++decodedCount_;

    const char* plates[5] = {
        BinaryData::pedal_plate_1_v1_jpg,
        BinaryData::pedal_plate_2_glow_jpg,
        BinaryData::pedal_plate_3_glow_v2_jpg,
        BinaryData::pedal_plate_4_glow_v3_jpg,
        BinaryData::pedal_plate_5_glow_v4_jpg
    };
    const int plateSizes[5] = {
        BinaryData::pedal_plate_1_v1_jpgSize,
        BinaryData::pedal_plate_2_glow_jpgSize,
        BinaryData::pedal_plate_3_glow_v2_jpgSize,
        BinaryData::pedal_plate_4_glow_v3_jpgSize,
        BinaryData::pedal_plate_5_glow_v4_jpgSize
    };
    for (size_t i = 0; i < 5; ++i)
    {
        const juce::Image raw = loadEmbedded(plates[i], plateSizes[i]);
        pedalPlates_[i] = applyAlphaMask(raw, mask);
        if (pedalPlates_[i].isValid())
            ++decodedCount_;
    }

    knobPedal_ = loadEmbedded(BinaryData::knob_pedal_png, BinaryData::knob_pedal_pngSize);
    knobBrass_ = loadEmbedded(BinaryData::knob_console_brass_png,
                              BinaryData::knob_console_brass_pngSize);
    harmonyAtlas_ = loadEmbedded(BinaryData::toggle_harmony_3pos_png,
                                 BinaryData::toggle_harmony_3pos_pngSize);
    voicingHighlightAtlas_ = loadEmbedded(BinaryData::voicing_labels_highlight_png,
                                          BinaryData::voicing_labels_highlight_pngSize);
    abAtlas_ = loadEmbedded(BinaryData::switch_ab_2pos_png, BinaryData::switch_ab_2pos_pngSize);
    fsButton_ = loadEmbedded(BinaryData::fs_button_png, BinaryData::fs_button_pngSize);
    iconUndo_ = loadEmbedded(BinaryData::icon_undo_png, BinaryData::icon_undo_pngSize);
    iconRedo_ = loadEmbedded(BinaryData::icon_redo_png, BinaryData::icon_redo_pngSize);
    iconSave_ = loadEmbedded(BinaryData::icon_save_png, BinaryData::icon_save_pngSize);
    iconGear_ = loadEmbedded(BinaryData::icon_gear_png, BinaryData::icon_gear_pngSize);
    iconMixLock_ = loadEmbedded(BinaryData::icon_mixlock_png, BinaryData::icon_mixlock_pngSize);
    iconLockClosed_ = loadEmbedded(BinaryData::icon_lock_closed_png,
                                   BinaryData::icon_lock_closed_pngSize);
    iconLockOpen_ = loadEmbedded(BinaryData::icon_lock_open_png,
                                 BinaryData::icon_lock_open_pngSize);
    iconCopy_ = loadEmbedded(BinaryData::icon_copy_png, BinaryData::icon_copy_pngSize);
    pedalShadow_ = loadEmbedded(BinaryData::pedal_shadow_png, BinaryData::pedal_shadow_pngSize);
    knobPedalShadow_ = loadEmbedded(BinaryData::knob_pedal_shadow_png,
                                    BinaryData::knob_pedal_shadow_pngSize);
    knobBrassShadow_ = loadEmbedded(BinaryData::knob_brass_shadow_png,
                                    BinaryData::knob_brass_shadow_pngSize);
    advancedWordGlow_ = loadEmbedded(BinaryData::advanced_word_glow_png,
                                     BinaryData::advanced_word_glow_pngSize);
    advancedWordMask_ = loadEmbedded(BinaryData::advanced_word_mask_png,
                                     BinaryData::advanced_word_mask_pngSize);
    fedorovLogoGlow_ = loadEmbedded(BinaryData::fedorov_logo_glow_png,
                                    BinaryData::fedorov_logo_glow_pngSize);
    fedorovLogoMask_ = loadEmbedded(BinaryData::fedorov_logo_mask_png,
                                    BinaryData::fedorov_logo_mask_pngSize);
    harmonyLabelsAtlas_ = loadEmbedded(BinaryData::harmony_labels_highlight_png,
                                       BinaryData::harmony_labels_highlight_pngSize);

    for (const auto* img : { &knobPedal_, &knobBrass_, &harmonyAtlas_, &voicingHighlightAtlas_,
                             &abAtlas_, &fsButton_,
                             &iconUndo_, &iconRedo_, &iconSave_, &iconGear_, &iconMixLock_,
                             &iconLockClosed_, &iconLockOpen_, &iconCopy_,
                             &pedalShadow_, &knobPedalShadow_, &knobBrassShadow_,
                             &advancedWordGlow_, &advancedWordMask_,
                             &fedorovLogoGlow_, &fedorovLogoMask_, &harmonyLabelsAtlas_ })
        if (img->isValid())
            ++decodedCount_;

    ready_ = consolePlate_.isValid() && pedalPlates_[0].isValid() && pedalPlates_[4].isValid()
             && knobPedal_.isValid() && knobBrass_.isValid() && harmonyAtlas_.isValid()
             && voicingHighlightAtlas_.isValid() && abAtlas_.isValid() && fsButton_.isValid()
             && iconCopy_.isValid() && pedalShadow_.isValid() && knobPedalShadow_.isValid()
             && knobBrassShadow_.isValid() && advancedWordGlow_.isValid()
             && advancedWordMask_.isValid() && fedorovLogoGlow_.isValid()
             && fedorovLogoMask_.isValid() && harmonyLabelsAtlas_.isValid();
}

void SpriteMipCache::setViewportCacheDisabledForTest(bool disabled)
{
    disableViewportCache_ = disabled;
    if (disabled)
    {
        consolePlateScaled_ = {};
        for (auto& comp : pedalComposites_)
            comp = {};
        pedalScaledRect_ = {};
        knobPedalMip_ = {};
        knobBrassMip_ = {};
        cachedDpiScale_ = 0.0f;
        cachedViewW_ = 0;
        cachedViewH_ = 0;
    }
}

void SpriteMipCache::ensureViewport(const UiLayout& layout, int viewW, int viewH,
                                    float dpiScale)
{
    if (disableViewportCache_)
        return;
    dpiScale = juce::jlimit(1.0f, 3.0f, dpiScale);
    if (! consolePlateScaled_.isValid() || cachedViewW_ != viewW || cachedViewH_ != viewH
        || std::abs(cachedDpiScale_ - dpiScale) > 0.005f)
        prepareViewport(layout, viewW, viewH, dpiScale);
}

void SpriteMipCache::prepareViewport(const UiLayout& layout, int viewW, int viewH,
                                     float dpiScale)
{
    if (viewW <= 0 || viewH <= 0 || layout.canvasW <= 0.0f || layout.canvasH <= 0.0f)
        return;
    dpiScale = juce::jlimit(1.0f, 3.0f, dpiScale);
    cachedDpiScale_ = dpiScale;
    cachedViewW_ = viewW;
    cachedViewH_ = viewH;
    const int physW = juce::jmax(1, juce::roundToInt(static_cast<float>(viewW) * dpiScale));
    const int physH = juce::jmax(1, juce::roundToInt(static_cast<float>(viewH) * dpiScale));

    const float sx = static_cast<float>(viewW) / layout.canvasW;
    const float sy = static_cast<float>(viewH) / layout.canvasH;
    consolePlateScaled_ = scaleImageHighQuality(consolePlate_, physW, physH);

    // Logical destination rect (dirty-rect bookkeeping stays in logical pixels).
    const float destX = layout.pedalRect.x * sx;
    const float destY = layout.pedalRect.y * sy;
    const float destW = layout.pedalRect.w * sx;
    const float destH = layout.pedalRect.h * sy;
    // Physical composite rect with the fractional offset baked into the grid.
    const float px = destX * dpiScale;
    const float py = destY * dpiScale;
    const float pwF = destW * dpiScale;
    const float phF = destH * dpiScale;
    const int cx0 = static_cast<int>(std::floor(px));
    const int cy0 = static_cast<int>(std::floor(py));
    const int cx1 = static_cast<int>(std::ceil(px + pwF));
    const int cy1 = static_cast<int>(std::ceil(py + phF));
    const int pw = juce::jmax(1, cx1 - cx0);
    const int ph = juce::jmax(1, cy1 - cy0);
    pedalScaledRect_ = { cx0, cy0, pw, ph };
    {
        const float gx0 = destX + destW * 0.04f;
        const float gy0 = destY + destH * 0.06f;
        const float gx1 = destX + destW * 0.96f;
        const float gy1 = destY + destH * 0.94f;
        pedalGlowDirtyRect_ = juce::Rectangle<float>(gx0, gy0, gx1 - gx0, gy1 - gy0)
            .getSmallestIntegerContainer().expanded(2)
            .getIntersection(juce::Rectangle<int>(0, 0, viewW, viewH));
    }
    for (int i = 0; i < 5; ++i)
    {
        juce::Image comp(juce::Image::RGB, pw, ph, false);
        {
            juce::Graphics g(comp);
            g.setColour(juce::Colours::white);
            g.setOpacity(1.0f);
            // Console background crop under the pedal (opaque base).
            g.drawImageAt(consolePlateScaled_, -cx0, -cy0);
            if (shadowRenderEnabled_ && pedalShadow_.isValid())
            {
                g.setImageResamplingQuality(juce::Graphics::highResamplingQuality);
                g.setColour(juce::Colours::white);
                g.setOpacity(1.0f);
                const juce::Rectangle<float> localDest(px - static_cast<float>(cx0),
                                                       py - static_cast<float>(cy0),
                                                       pwF, phF);
                g.drawImage(pedalShadow_, localDest,
                            juce::RectanglePlacement::stretchToFit, false);
            }
            const float energy = static_cast<float>(i) / 4.0f;
            if (energy > 0.01f)
            {
                const float cx = px + pwF * 0.5f - static_cast<float>(cx0);
                const float cy = py + phF * 0.5f - static_cast<float>(cy0);
                const float rx = pwF * 0.46f;
                const float ry = phF * 0.44f;
                juce::ColourGradient glow(layout.honey.withAlpha(0.10f * energy),
                                          cx, cy, layout.honey.withAlpha(0.0f),
                                          cx + rx, cy, true);
                g.setGradientFill(glow);
                g.fillEllipse(cx - rx, cy - ry, rx * 2.0f, ry * 2.0f);
            }
            // Plate is drawn directly at its exact fractional physical rect so
            // the pixel grid matches the direct HiDPI renderer (no half-pixel shift).
            g.setImageResamplingQuality(juce::Graphics::highResamplingQuality);
            g.setColour(juce::Colours::white);
            g.setOpacity(1.0f);
            const juce::Rectangle<float> localDest(px - static_cast<float>(cx0),
                                                   py - static_cast<float>(cy0),
                                                   pwF, phF);
            g.drawImage(pedalPlates_[static_cast<std::size_t>(i)], localDest,
                        juce::RectanglePlacement::stretchToFit, false);
        }
        pedalComposites_[static_cast<std::size_t>(i)] = comp;
    }

    const float maxKnobD = layout.mainKnobs[0].diameter;
    const float physicalDpiScale = dpiScale;
    const int pedalTarget = juce::roundToInt(maxKnobD * sx * physicalDpiScale * 2.0f);
    const int brassTarget = juce::roundToInt(layout.jackKnobDiameter * sx * physicalDpiScale * 2.0f);
    // If the 2x physical mip already reaches the native 256x256 source, use the
    // original directly with no extra resample step.
    knobPedalMip_ = pedalTarget >= 256
                        ? juce::Image()
                        : scaleImageHighQuality(knobPedal_, juce::jlimit(64, 255, pedalTarget),
                                                juce::jlimit(64, 255, pedalTarget));
    knobBrassMip_ = brassTarget >= 256
                        ? juce::Image()
                        : scaleImageHighQuality(knobBrass_, juce::jlimit(64, 255, brassTarget),
                                                juce::jlimit(64, 255, brassTarget));
}

const juce::Image& SpriteMipCache::icon(const juce::String& id) const noexcept
{
    if (id == "undo") return iconUndo_;
    if (id == "redo") return iconRedo_;
    if (id == "save") return iconSave_;
    if (id == "gear") return iconGear_;
    if (id == "mix_lock") return iconMixLock_;
    if (id == "lock_closed") return iconLockClosed_;
    if (id == "lock_open") return iconLockOpen_;
    if (id == "copy") return iconCopy_;
    return iconUndo_;
}

juce::String SpriteMipCache::presetsJsonText()
{
    return juce::String::fromUTF8(BinaryData::presets_5a_json,
                                  static_cast<size_t>(BinaryData::presets_5a_jsonSize));
}

void drawSpriteAlpha(juce::Graphics& g, const juce::Image& image,
                     juce::Rectangle<float> dest, float opacity)
{
    if (! image.isValid() || opacity <= 0.001f)
        return;
    const juce::Graphics::ScopedSaveState save(g);
    g.setColour(juce::Colours::white);
    g.setOpacity(juce::jlimit(0.0f, 1.0f, opacity));
    g.setImageResamplingQuality(juce::Graphics::highResamplingQuality);
    g.drawImage(image, dest, juce::RectanglePlacement::stretchToFit, false);
}

void drawSprite(juce::Graphics& g, const juce::Image& image, juce::Rectangle<float> dest)
{
    drawSpriteAlpha(g, image, dest, 1.0f);
}

void drawSpriteRotated(juce::Graphics& g, const juce::Image& image,
                       juce::Rectangle<float> dest, float angleRadians)
{
    if (! image.isValid())
        return;
    const juce::Graphics::ScopedSaveState save(g);
    g.setColour(juce::Colours::white);
    g.setOpacity(1.0f);
    g.setImageResamplingQuality(juce::Graphics::highResamplingQuality);
    const auto centre = dest.getCentre();
    g.addTransform(juce::AffineTransform::rotation(angleRadians, centre.x, centre.y));
    g.drawImage(image, dest, juce::RectanglePlacement::stretchToFit, false);
}

void drawSpriteRotatedFast(juce::Graphics& g, const juce::Image& image,
                           juce::Rectangle<float> dest, float angleRadians)
{
    if (! image.isValid())
        return;
    const juce::Graphics::ScopedSaveState save(g);
    g.setColour(juce::Colours::white);
    g.setOpacity(1.0f);
    g.setImageResamplingQuality(juce::Graphics::highResamplingQuality);
    const auto centre = dest.getCentre();
    g.addTransform(juce::AffineTransform::rotation(angleRadians, centre.x, centre.y));
    g.drawImage(image, dest, juce::RectanglePlacement::stretchToFit, false);
}

void drawSpriteCentred(juce::Graphics& g, const juce::Image& image,
                       juce::Rectangle<float> area, float opacity)
{
    if (! image.isValid())
        return;
    const juce::Graphics::ScopedSaveState save(g);
    g.setColour(juce::Colours::white);
    g.setOpacity(juce::jlimit(0.0f, 1.0f, opacity));
    g.setImageResamplingQuality(juce::Graphics::highResamplingQuality);
    g.drawImage(image, area, juce::RectanglePlacement::centred, false);
}
} // namespace vespera
