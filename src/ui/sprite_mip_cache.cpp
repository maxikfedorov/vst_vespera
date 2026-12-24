#include "sprite_mip_cache.h"

#include <BinaryData.h>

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

    for (const auto* img : { &knobPedal_, &knobBrass_, &harmonyAtlas_, &voicingHighlightAtlas_,
                             &abAtlas_, &fsButton_,
                             &iconUndo_, &iconRedo_, &iconSave_, &iconGear_, &iconMixLock_,
                             &iconLockClosed_, &iconLockOpen_ })
        if (img->isValid())
            ++decodedCount_;

    ready_ = consolePlate_.isValid() && pedalPlates_[0].isValid() && pedalPlates_[4].isValid()
             && knobPedal_.isValid() && knobBrass_.isValid() && harmonyAtlas_.isValid()
             && voicingHighlightAtlas_.isValid() && abAtlas_.isValid() && fsButton_.isValid();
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
    return iconUndo_;
}

juce::String SpriteMipCache::presetsJsonText()
{
    return juce::String::fromUTF8(BinaryData::presets_5a_json,
                                  static_cast<size_t>(BinaryData::presets_5a_jsonSize));
}

void drawSprite(juce::Graphics& g, const juce::Image& image, juce::Rectangle<float> dest)
{
    if (! image.isValid())
        return;
    const juce::Graphics::ScopedSaveState save(g);
    g.setColour(juce::Colours::white);
    g.setOpacity(1.0f);
    g.setImageResamplingQuality(juce::Graphics::highResamplingQuality);
    g.drawImage(image, dest, juce::RectanglePlacement::stretchToFit, false);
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

void drawSpriteCentred(juce::Graphics& g, const juce::Image& image,
                       juce::Rectangle<float> area, float opacity)
{
    if (! image.isValid())
        return;
    const juce::Graphics::ScopedSaveState save(g);
    g.setColour(juce::Colours::white);
    g.setOpacity(1.0f);
    g.setImageResamplingQuality(juce::Graphics::highResamplingQuality);
    if (opacity < 0.999f)
        g.beginTransparencyLayer(juce::jlimit(0.0f, 1.0f, opacity));
    g.drawImage(image, area, juce::RectanglePlacement::centred, false);
    if (opacity < 0.999f)
        g.endTransparencyLayer();
}
} // namespace vespera
