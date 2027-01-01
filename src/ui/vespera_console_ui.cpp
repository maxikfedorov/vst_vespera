#include "vespera_console_ui.h"

#include "plugin_processor.h"
#include "vespera_look_and_feel.h"

#include <cmath>
#include "simd_compat.h"

namespace vespera
{
namespace
{
constexpr float kPi = 3.14159265358979323846f;

float scaleX(const juce::Component& c, const UiLayout& L) noexcept
{
    return L.canvasW > 0.0f ? static_cast<float>(c.getWidth()) / L.canvasW : 1.0f;
}

float scaleY(const juce::Component& c, const UiLayout& L) noexcept
{
    return L.canvasH > 0.0f ? static_cast<float>(c.getHeight()) / L.canvasH : 1.0f;
}

void beginScaled(juce::Graphics& g, const juce::Component& c, const UiLayout& L)
{
    g.addTransform(juce::AffineTransform::scale(scaleX(c, L), scaleY(c, L)));
}

float graphicsDpiScale(juce::Graphics& g)
{
    return juce::jlimit(1.0f, 3.0f, g.getInternalContext().getPhysicalPixelScaleFactor());
}

void blitPhysicalImage(juce::Graphics& g, const juce::Image& image, int physX, int physY,
                       float dpiScale)
{
    if (! image.isValid())
        return;
    const juce::Graphics::ScopedSaveState save(g);
    g.addTransform(juce::AffineTransform::scale(1.0f / juce::jmax(1.0e-6f, dpiScale)));
    g.setColour(juce::Colours::white);
    g.setOpacity(1.0f);
    g.setImageResamplingQuality(juce::Graphics::highResamplingQuality);
    g.drawImageAt(image, physX, physY);
}

juce::Rectangle<float> clipCanvasFromGraphics(juce::Graphics& g, const juce::Component& c,
                                               const UiLayout& L)
{
    const auto clip = g.getClipBounds();
    const float sx = scaleX(c, L), sy = scaleY(c, L);
    return { static_cast<float>(clip.getX()) / juce::jmax(1.0e-6f, sx),
             static_cast<float>(clip.getY()) / juce::jmax(1.0e-6f, sy),
             static_cast<float>(clip.getWidth()) / juce::jmax(1.0e-6f, sx),
             static_cast<float>(clip.getHeight()) / juce::jmax(1.0e-6f, sy) };
}

void drawAtlasFrame(juce::Graphics& g, const juce::Image& atlas, int frame, int frames,
                    juce::Rectangle<float> dest, float opacity = 1.0f)
{
    if (! atlas.isValid() || frames <= 0 || opacity <= 0.001f)
        return;
    const float fw = static_cast<float>(atlas.getWidth()) / static_cast<float>(frames);
    const juce::Rectangle<float> src(static_cast<float>(frame) * fw, 0.0f, fw,
                                     static_cast<float>(atlas.getHeight()));
    const auto clipped = atlas.getClippedImage(src.toNearestInt());
    drawSpriteAlpha(g, clipped, dest, opacity);
}

juce::String boolText(bool v) { return v ? "ON" : "OFF"; }

juce::Colour lerpColour(juce::Colour a, juce::Colour b, float t)
{
    return a.interpolatedWith(b, juce::jlimit(0.0f, 1.0f, t));
}
} // namespace

void drawSoftKnobHalo(juce::Graphics& g, juce::Point<float> center, float spriteRadius,
                      float intensity, float outerRadius, juce::Colour honey,
                      juce::Colour champagne)
{
    juce::ignoreUnused(spriteRadius);
    if (intensity <= 0.001f || outerRadius <= 4.0f)
        return;
    constexpr int kStops = 16;
    const float R = outerRadius;
    juce::ColourGradient grad(champagne.withAlpha(intensity), center.x, center.y,
                              honey.withAlpha(0.0f), center.x + R, center.y, true);
    for (int i = 1; i <= kStops; ++i)
    {
        const float t = static_cast<float>(i) / static_cast<float>(kStops);
        float window = 1.0f;
        if (t > 0.80f)
        {
            const float u = juce::jlimit(0.0f, 1.0f, (t - 0.80f) / 0.20f);
            window = 1.0f - u * u * (3.0f - 2.0f * u);
        }
        const float alpha = (i == kStops)
                                ? 0.0f
                                : intensity * std::exp(-3.6f * t * t) * window;
        const auto col = champagne.interpolatedWith(honey, juce::jlimit(0.0f, 1.0f, t / 0.45f));
        grad.addColour(t, col.withAlpha(juce::jlimit(0.0f, 1.0f, alpha)));
    }
    g.setGradientFill(grad);
    const float d = R * 2.0f;
    g.fillRect(center.x - R, center.y - R, d, d);
}

// ---------------------------------------------------------------------------
// formatting helpers
// ---------------------------------------------------------------------------
juce::String formatParamValue(const ParamSpec& spec, float value)
{
    if (spec.type == ParamType::Bool)
        return boolText(value >= 0.5f);
    if (spec.type == ParamType::Choice)
    {
        const juce::StringArray labels =
            juce::StringArray::fromTokens(juce::String::fromUTF8(spec.choiceLabels), "|", "");
        const int idx = juce::jlimit(0, juce::jmax(0, labels.size() - 1),
                                     static_cast<int>(std::round(value)));
        return labels.isEmpty() ? juce::String(idx) : labels[idx];
    }
    const juce::String skew = juce::String::fromUTF8(spec.skewText);
    if (skew.contains("%"))
        return juce::String(value, 1) + " %";
    if (skew.startsWith("s "))
        return juce::String(value, 2) + " s";
    if (skew.contains("dB"))
        return (value >= 0.0f ? "+" : "") + juce::String(value, 1) + " dB";
    if (skew.contains("Hz"))
        return juce::String(juce::roundToInt(value)) + " Hz";
    if (skew.contains("ct"))
        return juce::String(value, 1) + " ct";
    if (skew.contains("ms"))
        return juce::String(juce::roundToInt(value)) + " ms";
    if (skew.contains("x"))
        return juce::String(value, 2) + " x";
    return juce::String(value, 2);
}

void drawFormattedValue(juce::Graphics& g, const ParamSpec& spec, float value,
                        juce::Rectangle<float> area, juce::Colour colour, float fontHeight)
{
    g.setColour(colour);
    g.setFont(VesperaLookAndFeel::uiFont(fontHeight));
    g.drawText(formatParamValue(spec, value), area, juce::Justification::centred, false);
}

// ---------------------------------------------------------------------------
// ConsoleBackground
// ---------------------------------------------------------------------------
ConsoleBackground::ConsoleBackground(SpriteMipCache& cache, const UiLayout& layout)
    : cache_(cache), layout_(layout)
{
    setInterceptsMouseClicks(false, false);
    setOpaque(true);
}

void ConsoleBackground::paint(juce::Graphics& g)
{
    const float dpiScale = graphicsDpiScale(g);
    cache_.ensureViewport(layout_, getWidth(), getHeight(), dpiScale);
    g.fillAll(layout_.obsidian);
    if (cache_.hasViewportCache() && cache_.consolePlateScaled().isValid())
    {
        blitPhysicalImage(g, cache_.consolePlateScaled(), 0, 0, dpiScale);
        return;
    }
    const juce::Graphics::ScopedSaveState save(g);
    beginScaled(g, *this, layout_);
    drawSprite(g, cache_.consolePlate(),
               juce::Rectangle<float>(0.0f, 0.0f, layout_.canvasW, layout_.canvasH));
}

// ---------------------------------------------------------------------------
// PedalFaceplate
// ---------------------------------------------------------------------------
PedalFaceplate::PedalFaceplate(SpriteMipCache& cache, const UiLayout& layout)
    : cache_(cache), layout_(layout)
{
    setInterceptsMouseClicks(false, false);
}

void PedalFaceplate::repaintTracked(juce::Rectangle<int> area)
{
    lastDirty_.clear();
    lastDirty_.add(area);
    repaint(area);
}

void PedalFaceplate::paint(juce::Graphics& g)
{
    const float dpiScale = graphicsDpiScale(g);
    cache_.ensureViewport(layout_, getWidth(), getHeight(), dpiScale);
    const float pos = reactive_ ? juce::jlimit(0.0f, 4.0f, stagePos_) : 0.0f;
    const float energy = pos / 4.0f;
    const int lo = juce::jlimit(0, 4, static_cast<int>(std::floor(pos)));
    const int hi = juce::jmin(4, lo + 1);
    const float frac = pos - static_cast<float>(lo);
    const juce::Graphics::ScopedSaveState save(g);

    const auto& compLo = cache_.pedalComposite(lo);
    if (cache_.hasViewportCache() && compLo.isValid())
    {
        const auto dest = cache_.pedalScaledRect();
        if (! frameCache_.isValid() || frameCache_.getWidth() != dest.getWidth()
            || frameCache_.getHeight() != dest.getHeight())
        {
            frameCache_ = juce::Image(juce::Image::RGB, dest.getWidth(), dest.getHeight(), false);
            cachePos_ = -1.0f;
        }
        g.setColour(juce::Colours::white);
        g.setImageResamplingQuality(juce::Graphics::highResamplingQuality);
        g.setOpacity(1.0f);
        if (frac <= 0.001f || hi == lo)
        {
            blitPhysicalImage(g, compLo, dest.getX(), dest.getY(), dpiScale);
            cachePos_ = pos;
            return;
        }
        const auto& compHi = cache_.pedalComposite(hi);
        if (! compHi.isValid())
        {
            blitPhysicalImage(g, compLo, dest.getX(), dest.getY(), dpiScale);
            return;
        }
        if (std::abs(cachePos_ - pos) > 0.0005f)
        {
            const juce::Image::BitmapData sLo(compLo, juce::Image::BitmapData::readOnly);
            const juce::Image::BitmapData sHi(compHi, juce::Image::BitmapData::readOnly);
            juce::Image::BitmapData dOut(frameCache_, juce::Image::BitmapData::writeOnly);
            const int t = juce::jlimit(0, 256, juce::roundToInt(frac * 256.0f));
            const int rowBytes = dest.getWidth() * 3;
            for (int y = 0; y < dest.getHeight(); ++y)
            {
                const auto* a = sLo.getLinePointer(y);
                const auto* b = sHi.getLinePointer(y);
                auto* o = dOut.getLinePointer(y);
                vespera::simd::mix16_u8(static_cast<const uint8_t*>(a), static_cast<const uint8_t*>(b),
                                        static_cast<uint8_t*>(o), rowBytes, t);
            }
            cachePos_ = pos;
        }
        blitPhysicalImage(g, frameCache_, dest.getX(), dest.getY(), dpiScale);
        return;
    }

    beginScaled(g, *this, layout_);
    const auto dest = layout_.pedalRect.toFloat();
    if (energy > 0.01f)
    {
        const auto centre = dest.getCentre();
        const float rx = dest.getWidth() * 0.46f;
        const float ry = dest.getHeight() * 0.44f;
        juce::ColourGradient glow(layout_.honey.withAlpha(0.10f * energy),
                                  centre.x, centre.y,
                                  layout_.honey.withAlpha(0.0f),
                                  centre.x + rx, centre.y, true);
        g.setGradientFill(glow);
        g.fillEllipse(centre.x - rx, centre.y - ry, rx * 2.0f, ry * 2.0f);
    }
    drawSprite(g, cache_.pedalPlate(lo), dest);
    if (frac > 0.001f && hi != lo)
        drawSpriteAlpha(g, cache_.pedalPlate(hi), dest, frac);
}

// ---------------------------------------------------------------------------
// LedSegmentMeter
// ---------------------------------------------------------------------------
LedSegmentMeter::LedSegmentMeter(const UiLayout& layout, bool isOutput)
    : layout_(layout), isOutput_(isOutput)
{
    setInterceptsMouseClicks(false, false);
}

void LedSegmentMeter::reset()
{
    levelDb_ = { -160.0f, -160.0f };
    peakDb_ = { -160.0f, -160.0f };
    peakHoldSec_ = { 0.0f, 0.0f };
    lastPaintL_ = -999.0f;
    lastPaintR_ = -999.0f;
}

void LedSegmentMeter::updateLevels(float dbL, float dbR, float dtSeconds)
{
    const float dt = juce::jlimit(0.001f, 0.25f, dtSeconds);
    const float attack = 1.0f - std::exp(-dt / 0.004f);
    const float decay = 1.0f - std::exp(-dt / 0.120f);
    const float target[2] = { dbL, dbR };
    for (size_t ch = 0; ch < 2; ++ch)
    {
        float& lvl = levelDb_[ch];
        const float tgt = target[ch];
        const float coeff = tgt > lvl ? attack : decay;
        lvl += (tgt - lvl) * coeff;
        if (tgt < -90.0f && lvl < -90.0f)
            lvl = -160.0f;
        if (lvl > peakDb_[ch])
        {
            peakDb_[ch] = lvl;
            peakHoldSec_[ch] = 1.2f;
        }
        else
        {
            peakHoldSec_[ch] -= dt;
            if (peakHoldSec_[ch] <= 0.0f)
            {
                peakDb_[ch] += (-160.0f - peakDb_[ch]) * decay;
                if (peakDb_[ch] < -90.0f)
                    peakDb_[ch] = -160.0f;
            }
        }
    }
}

bool LedSegmentMeter::updateLevelsAndDirty(float dbL, float dbR, float dtSeconds)
{
    const float oldLevel[2] = { levelDb_[0], levelDb_[1] };
    const float oldPeak[2] = { peakDb_[0], peakDb_[1] };
    updateLevels(dbL, dbR, dtSeconds);
    const auto& grooves = isOutput_ ? layout_.groovesOut : layout_.groovesIn;
    const float sx = scaleX(*this, layout_);
    const float sy = scaleY(*this, layout_);
    const auto bounds = getLocalBounds();
    lastDirty_.clear();
    for (int ch = 0; ch < 2; ++ch)
    {
        const float vals[4] = { oldLevel[ch], levelDb_[ch], oldPeak[ch], peakDb_[ch] };
        bool any = false;
        float top = 1.0e9f;
        for (float v : vals)
            if (v > -89.0f)
            {
                any = true;
                top = juce::jmin(top, meterDbToY(layout_, v));
            }
        if (! any)
            continue;
        const auto gr = grooves[static_cast<size_t>(ch)].toFloat();
        if (gr.getWidth() <= 0.0f || gr.getHeight() <= 0.0f)
            continue;
        const juce::Rectangle<float> canvas(gr.getX() - 2.0f, top - 3.0f,
                                            gr.getWidth() + 4.0f,
                                            gr.getBottom() + 2.0f - (top - 3.0f));
        const juce::Rectangle<int> px =
            juce::Rectangle<float>(canvas.getX() * sx, canvas.getY() * sy,
                                   canvas.getWidth() * sx, canvas.getHeight() * sy)
                .getSmallestIntegerContainer().expanded(1).getIntersection(bounds);
        lastDirty_.add(px);
    }
    return lastDirty_.count > 0;
}

void LedSegmentMeter::repaintLastDirty()
{
    for (int i = 0; i < lastDirty_.count; ++i)
        repaint(lastDirty_.rects[static_cast<size_t>(i)]);
}

void LedSegmentMeter::setSnapshotLevels(float dbL, float dbR)
{
    levelDb_ = { dbL, dbR };
    peakDb_ = { dbL, dbR };
    peakHoldSec_ = { 0.0f, 0.0f };
}

bool LedSegmentMeter::isSettled() const noexcept
{
    for (size_t ch = 0; ch < 2; ++ch)
        if (levelDb_[ch] > -89.0f || peakDb_[ch] > -89.0f || peakHoldSec_[ch] > 0.0f)
            return false;
    return true;
}

void LedSegmentMeter::paint(juce::Graphics& g)
{
    const auto& grooves = isOutput_ ? layout_.groovesOut : layout_.groovesIn;
    const juce::Rectangle<float> clipCanvas = clipCanvasFromGraphics(g, *this, layout_);
    const juce::Graphics::ScopedSaveState save(g);
    beginScaled(g, *this, layout_);

    constexpr int kSegments = 52;
    const float level[2] = { levelDb_[0], levelDb_[1] };
    const float peak[2] = { peakDb_[0], peakDb_[1] };

    for (int ch = 0; ch < 2; ++ch)
    {
        const auto gr = grooves[static_cast<size_t>(ch)].toFloat();
        if (gr.getWidth() <= 0.0f || gr.getHeight() <= 0.0f)
            continue;
        if (! gr.expanded(3.0f, 3.0f).intersects(clipCanvas))
            continue;
        const float pitch = gr.getHeight() / static_cast<float>(kSegments);
        const float segH = juce::jmax(2.0f, pitch - 1.7f);

        const float yLevel = juce::jlimit(gr.getY(), gr.getBottom(),
                                          meterDbToY(layout_, level[ch]));
        const float yPeak = juce::jlimit(gr.getY(), gr.getBottom(),
                                         meterDbToY(layout_, peak[ch]));

        // Soft bloom behind the lit column.
        if (level[ch] > -89.0f)
        {
            juce::ColourGradient bloom(layout_.meterGold.withAlpha(0.16f),
                                       gr.getX(), yLevel,
                                       layout_.meterGold.withAlpha(0.02f),
                                       gr.getX(), gr.getBottom(), false);
            g.setGradientFill(bloom);
            g.fillRect(gr.getX() - 1.0f, yLevel, gr.getWidth() + 2.0f,
                       gr.getBottom() - yLevel);
        }

        for (int i = 0; i < kSegments; ++i)
        {
            const float segBottom = gr.getBottom() - static_cast<float>(i) * pitch;
            const float segTop = segBottom - segH;
            if (! juce::Rectangle<float>(gr.getX(), segTop, gr.getWidth(), segH)
                     .expanded(1.0f).intersects(clipCanvas))
                continue;
            const float segCentre = 0.5f * (segTop + segBottom);
            const float t = static_cast<float>(i) / static_cast<float>(kSegments - 1);
            juce::Colour lit = t < 0.55f ? lerpColour(layout_.honey, layout_.meterGold, t / 0.55f)
                                         : lerpColour(layout_.meterGold, layout_.champagne,
                                                      (t - 0.55f) / 0.45f);
            const bool isLit = level[ch] > -89.0f && segCentre >= yLevel;
            g.setColour(isLit ? lit : juce::Colour(0xFF231E18));
            g.fillRoundedRectangle(gr.getX(), segTop, gr.getWidth(), segH, 0.8f);
        }

        if (peak[ch] > -89.0f)
        {
            g.setColour(layout_.champagne);
            g.fillRect(gr.getX() - 0.5f, yPeak - 1.0f, gr.getWidth() + 1.0f, 1.6f);
        }
    }
}

// ---------------------------------------------------------------------------
// TopConsoleBar
// ---------------------------------------------------------------------------
TopConsoleBar::TopConsoleBar(const SpriteMipCache& cache, const UiLayout& layout,
                             VesperaAudioProcessor& processor)
    : cache_(cache), layout_(layout), processor_(processor)
{
    setWantsKeyboardFocus(false);
}

juce::Point<float> TopConsoleBar::toBase(juce::Point<float> p) const noexcept
{
    const float s = scaleX(*this, layout_);
    return s > 0.0f ? p / s : p;
}

juce::Rectangle<int> TopConsoleBar::toPx(juce::Rectangle<float> r) const noexcept
{
    const float sx = scaleX(*this, layout_), sy = scaleY(*this, layout_);
    return juce::Rectangle<float>(r.getX() * sx, r.getY() * sy, r.getWidth() * sx,
                                  r.getHeight() * sy)
        .getSmallestIntegerContainer().expanded(2).getIntersection(getLocalBounds());
}

void TopConsoleBar::setPresetName(const juce::String& name, bool dirty)
{
    if (presetName_ == name && dirty_ == dirty)
        return;
    presetName_ = name;
    dirty_ = dirty;
    repaint(toPx(layout_.capsuleOuter.toFloat()).expanded(2));
}

void TopConsoleBar::setUndoRedoState(bool canUndo, bool canRedo)
{
    if (canUndo_ == canUndo && canRedo_ == canRedo)
        return;
    canUndo_ = canUndo;
    canRedo_ = canRedo;
    juce::Rectangle<int> dirty;
    for (const auto& ic : layout_.topIcons)
        if (ic.id == "undo" || ic.id == "redo")
            dirty = dirty.getUnion(toPx(ic.clickZone.toFloat()));
    repaint(dirty);
}

void TopConsoleBar::setAbSlot(int slot)
{
    if (abSlot_ == slot)
        return;
    abSlot_ = slot;
    const float size = layout_.abDrawSize > 0.0f ? layout_.abDrawSize : 42.0f;
    repaint(toPx({ layout_.abCenter.x - size * 0.5f, layout_.abCenter.y - size * 0.5f,
                   size, size }).expanded(2));
}

juce::Rectangle<int> TopConsoleBar::copyDirtyPx() const noexcept
{
    const auto zone = layout_.abCopyClick.toFloat().getUnion(layout_.abCopyBBox.toFloat())
                          .expanded(14.0f);
    return toPx(zone);
}

bool TopConsoleBar::copyPointContains(juce::Point<float> p) const noexcept
{
    return layout_.abCopyClick.contains(p.x, p.y);
}

void TopConsoleBar::startCopyFlash()
{
    copyFlashElapsedMs_ = 0.0;
    copyFlash_ = 0.0f;
    copyFlashLastMs_ = juce::Time::getMillisecondCounterHiRes();
    startTimerHz(60);
    const auto dirty = copyDirtyPx();
    if (! dirty.isEmpty())
        repaint(dirty);
}

void TopConsoleBar::updateCopyFlash(double deltaMs)
{
    if (deltaMs <= 0.0)
        return;
    copyFlashElapsedMs_ += deltaMs;
    if (copyFlashElapsedMs_ >= 180.0)
    {
        copyFlashElapsedMs_ = 180.0;
        copyFlash_ = 0.0f;
        stopTimer();
    }
    else
    {
        const float phase = static_cast<float>(copyFlashElapsedMs_ / 180.0 * juce::MathConstants<double>::pi);
        copyFlash_ = std::sin(phase);
    }
}

void TopConsoleBar::advanceCopyFlashForTest(double deltaMs)
{
    updateCopyFlash(deltaMs);
    const auto dirty = copyDirtyPx();
    if (! dirty.isEmpty())
        repaint(dirty);
}

void TopConsoleBar::timerCallback()
{
    const double now = juce::Time::getMillisecondCounterHiRes();
    const double delta = juce::jlimit(0.0, 50.0, now - copyFlashLastMs_);
    copyFlashLastMs_ = now;
    updateCopyFlash(delta);
    const auto dirty = copyDirtyPx();
    if (! dirty.isEmpty())
        repaint(dirty);
}

juce::String TopConsoleBar::getTooltip()
{
    const auto p = mouseBase_;
    if (copyPointContains(p))
        return juce::String::fromUTF8(processor_.activeAbSlot() == 0
                                          ? "Copy A \xE2\x86\x92 B"
                                          : "Copy B \xE2\x86\x92 A");
    if (layout_.aboutBBox.contains(p.x, p.y))
        return "About VESPERA by FEDOROV";
    const auto cap = layout_.capsuleOuter;
    if (cap.contains(p.x, p.y))
    {
        if (p.x < layout_.leftArrow.x + 14.0f)
            return "Previous preset";
        if (p.x > layout_.rightArrow.x - 14.0f)
            return "Next preset";
        return "Preset list";
    }
    for (const auto& ic : layout_.topIcons)
        if (ic.clickZone.contains(p.x, p.y))
            return ic.label;
    const float dx = p.x - layout_.abCenter.x;
    const float dy = p.y - layout_.abCenter.y;
    if (dx * dx + dy * dy <= 18.0f * 18.0f)
        return "A/B compare";
    return {};
}

void TopConsoleBar::paint(juce::Graphics& g)
{
    const juce::Rectangle<float> clipCanvas = clipCanvasFromGraphics(g, *this, layout_);
    const juce::Graphics::ScopedSaveState save(g);
    beginScaled(g, *this, layout_);

    // Preset selector: no frames, fills or outlines - only name + arrows.
    // FEDOROV / A / B are baked in the plate.

    // Arrows: left arrow points LEFT, right arrow points RIGHT.
    const auto outer = layout_.capsuleOuter.toFloat();
    const juce::Rectangle<float> textArea(outer.getX() + 44.0f, outer.getY(),
                                          outer.getWidth() - 88.0f, outer.getHeight());
    if (outer.expanded(8.0f).intersects(clipCanvas))
    {
        g.setColour(layout_.brass);
        const auto la = layout_.leftArrow;
        const auto ra = layout_.rightArrow;
        {
            juce::Path p;
            p.addTriangle(la.x - 4.6f, la.y, la.x + 4.4f, la.y - 5.2f, la.x + 4.4f, la.y + 5.2f);
            g.fillPath(p);
        }
        {
            juce::Path p;
            p.addTriangle(ra.x + 4.6f, ra.y, ra.x - 4.4f, ra.y - 5.2f, ra.x - 4.4f, ra.y + 5.2f);
            g.fillPath(p);
        }
        // Preset name + dirty marker (larger type, generous air to arrows/edges).
        juce::String text = presetName_;
        if (dirty_)
            text += " *";
        g.setColour(layout_.ivory);
        g.setFont(VesperaLookAndFeel::uiFont(14.5f));
        g.drawFittedText(text, textArea.toNearestInt(), juce::Justification::centred, 1, 0.72f);
    }

    // Top vector icons in their reference ROIs.
    for (const auto& ic : layout_.topIcons)
    {
        if (! ic.clickZone.toFloat().expanded(4.0f).intersects(clipCanvas))
            continue;
        if (ic.clickZone.contains(mouseBase_.x, mouseBase_.y))
        {
            g.setColour(layout_.brass.withAlpha(0.12f));
            g.fillRoundedRectangle(ic.clickZone.toFloat().reduced(2.0f), 4.0f);
        }
        const auto img = cache_.icon(ic.id);
        const float iw = ic.bbox.w > 0.0f ? ic.bbox.w : 24.0f;
        const float ih = ic.bbox.h > 0.0f ? ic.bbox.h : 24.0f;
        const juce::Rectangle<float> dest(ic.center.x - iw * 0.5f,
                                          ic.center.y - ih * 0.5f, iw, ih);
        bool dim = false;
        if (ic.id == "undo") dim = ! canUndo_;
        if (ic.id == "redo") dim = ! canRedo_;
        drawSpriteCentred(g, img, dest, dim ? 0.34f : 1.0f);
    }

    // A/B switch sprite, strictly between baked A and B letters.
    const float abSize = layout_.abDrawSize > 0.0f ? layout_.abDrawSize : 42.0f;
    const juce::Rectangle<float> abDest(layout_.abCenter.x - abSize * 0.5f,
                                        layout_.abCenter.y - abSize * 0.5f,
                                        abSize, abSize);
    if (abDest.expanded(4.0f).intersects(clipCanvas))
        drawAtlasFrame(g, cache_.abAtlas(), juce::jlimit(0, 1, abSlot_), 2, abDest);

    // A<->B copy glyph (right of B) with soft hover halo and 180 ms flash.
    if (layout_.abCopyBBox.toFloat().expanded(14.0f).intersects(clipCanvas))
    {
        const float hoverAmt = copyHover_ ? 1.0f : 0.0f;
        const float flash = copyFlash_;
        if (hoverAmt > 0.001f || flash > 0.001f)
        {
            drawSoftKnobHalo(g, layout_.abCopyCenter, 6.0f,
                             0.16f * hoverAmt + 0.36f * flash, 22.0f,
                             layout_.honey, layout_.champagne);
            if (flash > 0.001f)
            {
                g.setColour(layout_.champagne.withAlpha(0.80f * flash));
                g.drawRoundedRectangle(layout_.abCopyBBox.toFloat().expanded(3.0f), 4.5f, 1.2f);
            }
        }
        const auto& copyIcon = cache_.icon("copy");
        if (copyIcon.isValid())
        {
            const float opacity = juce::jlimit(0.0f, 1.0f,
                0.85f + 0.15f * juce::jmax(hoverAmt, flash));
            drawSpriteCentred(g, copyIcon, layout_.abCopyBBox.toFloat(), opacity);
        }
    }
}

void TopConsoleBar::mouseMove(const juce::MouseEvent& e)
{
    mouseBase_ = toBase(e.position);
    const bool nowHover = copyPointContains(mouseBase_);
    if (nowHover != copyHover_)
    {
        copyHover_ = nowHover;
        const auto dirty = copyDirtyPx();
        if (! dirty.isEmpty())
            repaint(dirty);
    }
    repaint();
}

void TopConsoleBar::mouseExit(const juce::MouseEvent&)
{
    mouseBase_ = { -1000.0f, -1000.0f };
    if (copyHover_)
    {
        copyHover_ = false;
        const auto dirty = copyDirtyPx();
        if (! dirty.isEmpty())
            repaint(dirty);
    }
    repaint();
}

void TopConsoleBar::mouseDown(const juce::MouseEvent& e)
{
    mouseBase_ = toBase(e.position);
    if (onWake)
        onWake();
    const auto p = mouseBase_;
    if (layout_.aboutBBox.contains(p.x, p.y))
    {
        if (onAbout) onAbout();
        return;
    }
    const auto cap = layout_.capsuleOuter;
    if (cap.contains(p.x, p.y))
    {
        if (p.x < layout_.leftArrow.x + 14.0f)
        {
            if (onPrevious) onPrevious();
        }
        else if (p.x > layout_.rightArrow.x - 14.0f)
        {
            if (onNext) onNext();
        }
        else
        {
            if (onPresetMenu) onPresetMenu();
        }
        return;
    }
    for (const auto& ic : layout_.topIcons)
    {
        if (! ic.clickZone.contains(p.x, p.y))
            continue;
        if (ic.id == "save" && onSave) onSave();
        else if (ic.id == "undo" && onUndo) onUndo();
        else if (ic.id == "redo" && onRedo) onRedo();
        else if (ic.id == "gear" && onGear) onGear();
        return;
    }
    if (copyPointContains(p))
    {
        startCopyFlash();
        if (onAbCopy)
            onAbCopy();
        return;
    }
    const float dx = p.x - layout_.abCenter.x;
    const float dy = p.y - layout_.abCenter.y;
    if (dx * dx + dy * dy <= 18.0f * 18.0f)
    {
        if (onToggleAb)
            onToggleAb();
        return;
    }
    if (onEmptyClick)
        onEmptyClick();
}

// ---------------------------------------------------------------------------
// PedalControls
// ---------------------------------------------------------------------------
PedalControls::PedalControls(const SpriteMipCache& cache, const UiLayout& layout,
                             juce::AudioProcessorValueTreeState& apvts,
                             VesperaAudioProcessor& processor)
    : cache_(cache), layout_(layout), apvts_(apvts), processor_(processor)
{
}

void PedalControls::markDirty(juce::Rectangle<int> area)
{
    area = area.getIntersection(getLocalBounds());
    if (area.isEmpty())
        return;
    lastDirty_.clear();
    lastDirty_.add(area);
    repaint(area);
}

juce::Rectangle<int> PedalControls::canvasToPx(juce::Rectangle<float> r) const noexcept
{
    const float sx = scaleX(*this, layout_), sy = scaleY(*this, layout_);
    return juce::Rectangle<float>(r.getX() * sx, r.getY() * sy, r.getWidth() * sx,
                                  r.getHeight() * sy)
        .getSmallestIntegerContainer().expanded(1).getIntersection(getLocalBounds());
}

juce::Rectangle<int> PedalControls::knobDirtyPx(int knobIndex, bool withReadout) const noexcept
{
    if (knobIndex < 0 || knobIndex >= 6)
        return {};
    const auto& k = layout_.mainKnobs[static_cast<size_t>(knobIndex)];
    const float d = k.diameter;
    const float pad = 13.0f;
    juce::Rectangle<float> area(k.center.x - d * 0.5f - pad,
                                k.center.y - d * 0.5f - pad, d + pad * 2.0f, d + pad * 2.0f);
    if (withReadout)
        area = area.getUnion({ k.center.x - 35.0f, k.center.y - 58.0f, 70.0f, 26.0f });
    return canvasToPx(area);
}

void PedalControls::syncHarmonyState()
{
    auto* raw = apvts_.getRawParameterValue("CORE_HARMONY");
    const int newIndex = raw != nullptr
                             ? juce::jlimit(0, 2, juce::roundToInt(raw->load()))
                             : 1;
    if (newIndex == harmonyIndex_)
        return;
    const int oldIndex = harmonyIndex_;
    harmonyIndex_ = newIndex;
    if (std::abs(newIndex - oldIndex) == 2)
    {
        startHarmonyTransition(oldIndex, newIndex);
    }
    else
    {
        stopTimer();
        harmonyVisualFrom_ = harmonyVisualTo_ = newIndex;
        harmonyTransitionT_ = 1.0f;
        harmonyTransitioning_ = false;
    }
    markDirty(getLocalBounds());
}

void PedalControls::startHarmonyTransition(int from, int to)
{
    harmonyVisualFrom_ = juce::jlimit(0, 2, from);
    harmonyVisualTo_ = juce::jlimit(0, 2, to);
    harmonyTransitionT_ = 0.0f;
    harmonyTransitioning_ = true;
    if (! isTimerRunning())
        startTimerHz(60);
}

void PedalControls::timerCallback()
{
    harmonyTransitionT_ = juce::jmin(1.0f,
        harmonyTransitionT_ + (1.0f / 60.0f) / 0.055f);
    if (harmonyTransitionT_ >= 1.0f)
    {
        harmonyVisualFrom_ = harmonyVisualTo_ = harmonyIndex_;
        harmonyTransitionT_ = 1.0f;
        harmonyTransitioning_ = false;
        stopTimer();
    }
    markDirty(getLocalBounds());
}

int PedalControls::harmonyIndexFromPoint(juce::Point<float> p) const noexcept
{
    const auto r = layout_.harmonyDrawRect.toFloat();
    if (p.y < r.getY() + r.getHeight() / 3.0f)
        return 0;
    if (p.y > r.getY() + r.getHeight() * 2.0f / 3.0f)
        return 2;
    return 1;
}

juce::Point<float> PedalControls::toBase(juce::Point<float> p) const noexcept
{
    const float s = scaleX(*this, layout_);
    return s > 0.0f ? p / s : p;
}

juce::RangedAudioParameter* PedalControls::param(const juce::String& id) const noexcept
{
    return apvts_.getParameter(id);
}

float PedalControls::normalised(const juce::String& id) const noexcept
{
    auto* raw = apvts_.getRawParameterValue(id);
    auto* p = param(id);
    if (raw == nullptr || p == nullptr)
        return 0.0f;
    return juce::jlimit(0.0f, 1.0f, p->convertTo0to1(raw->load()));
}

void PedalControls::setNormalised(const juce::String& id, float norm)
{
    if (auto* p = param(id))
        p->setValueNotifyingHost(juce::jlimit(0.0f, 1.0f, norm));
}

void PedalControls::beginGesture(const juce::String& id)
{
    if (auto* p = param(id))
        p->beginChangeGesture();
}

void PedalControls::endGesture(const juce::String& id)
{
    if (auto* p = param(id))
        p->endChangeGesture();
}

void PedalControls::setChoice(const juce::String& id, int choice)
{
    const int idx = findParamIndex(id.toRawUTF8());
    if (idx < 0)
        return;
    const auto& spec = kParamSpecs[static_cast<size_t>(idx)];
    const int clamped = juce::jlimit(0, static_cast<int>(spec.maxValue), choice);
    if (auto* p = param(id))
    {
        p->beginChangeGesture();
        p->setValueNotifyingHost(p->convertTo0to1(static_cast<float>(clamped)));
        p->endChangeGesture();
    }
}

void PedalControls::cycleChoice(const juce::String& id, int delta)
{
    const int idx = findParamIndex(id.toRawUTF8());
    if (idx < 0)
        return;
    const auto& spec = kParamSpecs[static_cast<size_t>(idx)];
    auto* raw = apvts_.getRawParameterValue(id);
    const int cur = raw != nullptr ? juce::roundToInt(raw->load()) : 0;
    int next = cur + delta;
    const int maxChoice = static_cast<int>(spec.maxValue);
    if (next > maxChoice) next = maxChoice;
    if (next < 0) next = 0;
    if (next != cur)
        setChoice(id, next);
}

bool PedalControls::inKnobHit(int index, juce::Point<float> p) const noexcept
{
    const auto& k = layout_.mainKnobs[static_cast<size_t>(index)];
    const float dx = p.x - k.center.x;
    const float dy = p.y - k.center.y;
    const float r = k.diameter * 0.5f + 4.0f;
    return dx * dx + dy * dy <= r * r;
}

bool PedalControls::inHarmonyHit(juce::Point<float> p) const noexcept
{
    const auto r = layout_.harmonyDrawRect.toFloat().expanded(8.0f, 8.0f);
    return r.contains(p);
}

bool PedalControls::inVoicingHit(juce::Point<float> p) const noexcept
{
    const float dx = p.x - layout_.voicingCenter.x;
    const float dy = p.y - layout_.voicingCenter.y;
    const float r = layout_.voicingDiameter * 0.5f + 5.0f;
    if (dx * dx + dy * dy <= r * r)
        return true;
    for (const auto& v : layout_.voicing)
        if (v.labelRect.toFloat().expanded(3.0f).contains(p))
            return true;
    return false;
}

bool PedalControls::inFootswitchHit(int index, juce::Point<float> p) const noexcept
{
    const auto& f = layout_.footswitches[static_cast<size_t>(index)];
    const float dx = p.x - f.center.x;
    const float dy = p.y - f.center.y;
    const float r = f.diameter * 0.5f + 4.0f;
    return dx * dx + dy * dy <= r * r;
}

int PedalControls::knobAt(juce::Point<float> p) const noexcept
{
    for (int i = 0; i < 6; ++i)
        if (inKnobHit(i, p))
            return i;
    return -1;
}

int PedalControls::footswitchAt(juce::Point<float> p) const noexcept
{
    for (int i = 0; i < 2; ++i)
        if (inFootswitchHit(i, p))
            return i;
    return -1;
}

bool PedalControls::hitTest(int x, int y)
{
    if (! isVisible())
        return false;
    const auto p = toBase(juce::Point<float>(static_cast<float>(x), static_cast<float>(y)));
    return knobAt(p) >= 0 || inHarmonyHit(p) || inVoicingHit(p) || footswitchAt(p) >= 0;
}

juce::String PedalControls::getTooltip()
{
    const auto p = mouseBase_;
    const int fs = footswitchAt(p);
    if (fs == 0) return "Chamber footswitch (CORE_CHAMBER_ON)";
    if (fs == 1) return "Aether footswitch (CORE_AETHER_ON)";
    return {};
}

void PedalControls::drawReadout(juce::Graphics& g, int knobIndex) const
{
    const auto& k = layout_.mainKnobs[static_cast<size_t>(knobIndex)];
    const int idx = findParamIndex(k.id.toRawUTF8());
    if (idx < 0)
        return;
    const auto& spec = kParamSpecs[static_cast<size_t>(idx)];
    auto* raw = apvts_.getRawParameterValue(k.id);
    const float value = raw != nullptr ? raw->load() : spec.defaultValue;
    // Compact value-only readout: the parameter name is already baked on the pedal.
    const juce::Rectangle<float> box(k.center.x - 33.0f, k.center.y - 56.0f, 66.0f, 22.0f);
    g.setColour(juce::Colour(0xF0151311));
    g.fillRoundedRectangle(box, 5.0f);
    g.setColour(layout_.brass.withAlpha(0.75f));
    g.drawRoundedRectangle(box, 5.0f, 1.0f);
    drawFormattedValue(g, spec, value, box, layout_.ivory, 11.0f);
}

void PedalControls::paint(juce::Graphics& g)
{
    const juce::Rectangle<float> clipCanvas = clipCanvasFromGraphics(g, *this, layout_);
    const juce::Graphics::ScopedSaveState save(g);
    beginScaled(g, *this, layout_);

    // 6 main knobs.
    for (int i = 0; i < 6; ++i)
    {
        const auto& k = layout_.mainKnobs[static_cast<size_t>(i)];
        const float d = k.diameter;
        const juce::Rectangle<float> dest(k.center.x - d * 0.5f, k.center.y - d * 0.5f, d, d);
        if (! dest.expanded(18.0f).intersects(clipCanvas))
            continue;
        const float norm = normalised(k.id);
        const float angle = (-135.0f + 270.0f * norm) * kPi / 180.0f;
        if (cache_.shadowsEnabled() && cache_.knobPedalShadow().isValid())
            drawSpriteAlpha(g, cache_.knobPedalShadow(),
                            { k.center.x - 48.0f, k.center.y - 48.0f, 96.0f, 96.0f }, 1.0f);
        if (hoverKnob_ == i || dragKnob_ == i)
            drawSoftKnobHalo(g, k.center, d * 0.5f,
                             dragKnob_ == i ? 0.20f : 0.16f, 38.0f,
                             layout_.honey, layout_.champagne);
        if (cache_.knobPedalMip().isValid())
            drawSpriteRotatedFast(g, cache_.knobPedalMip(), dest, angle);
        else
            drawSpriteRotated(g, cache_.knobPedal(), dest, angle);
    }

    // HARMONY 3-position lever: fixed hinge, 55 ms crossfade RAW<->LOCK via ADAPT.
    {
        const auto dest = layout_.harmonyDrawRect.toFloat();
        if (dest.expanded(6.0f).intersects(clipCanvas))
        {
            if (harmonyTransitioning_)
            {
                if (harmonyTransitionT_ < 0.5f)
                {
                    const float k = harmonyTransitionT_ * 2.0f;
                    drawAtlasFrame(g, cache_.harmonyAtlas(), harmonyVisualFrom_, 3, dest, 1.0f - k);
                    drawAtlasFrame(g, cache_.harmonyAtlas(), 1, 3, dest, k);
                }
                else
                {
                    const float k = (harmonyTransitionT_ - 0.5f) * 2.0f;
                    drawAtlasFrame(g, cache_.harmonyAtlas(), 1, 3, dest, 1.0f - k);
                    drawAtlasFrame(g, cache_.harmonyAtlas(), harmonyVisualTo_, 3, dest, k);
                }
            }
            else
            {
                drawAtlasFrame(g, cache_.harmonyAtlas(), harmonyIndex_, 3, dest, 1.0f);
            }
        }
    }

    // VOICING selector at calibrated angles + active word highlight.
    {
        auto* raw = apvts_.getRawParameterValue("CORE_VOICING");
        const int choice = raw != nullptr ? juce::jlimit(0, 2, juce::roundToInt(raw->load())) : 0;
        const auto& vp = layout_.voicing[static_cast<size_t>(choice)];
        const float d = layout_.voicingDiameter;
        const juce::Rectangle<float> dest(layout_.voicingCenter.x - d * 0.5f,
                                          layout_.voicingCenter.y - d * 0.5f, d, d);
        const auto lr = vp.labelRect.toFloat();
        juce::Rectangle<float> vclip = dest.expanded(16.0f);
        for (const auto& v : layout_.voicing)
            if (v.labelRect.w > 0.0f && v.labelRect.h > 0.0f)
                vclip = vclip.getUnion(v.labelRect.toFloat().expanded(4.0f));
        if (vclip.intersects(clipCanvas))
        {
            const float angle = vp.angleDegFromTop * kPi / 180.0f;
            if (cache_.shadowsEnabled() && cache_.knobPedalShadow().isValid())
                drawSpriteAlpha(g, cache_.knobPedalShadow(),
                                { layout_.voicingCenter.x - 48.0f,
                                  layout_.voicingCenter.y - 48.0f, 96.0f, 96.0f }, 1.0f);
            if (draggingVoicing_)
                drawSoftKnobHalo(g, layout_.voicingCenter, d * 0.5f, 0.20f, 32.0f,
                                 layout_.honey, layout_.champagne);
            if (cache_.knobPedalMip().isValid())
                drawSpriteRotatedFast(g, cache_.knobPedalMip(), dest, angle);
            else
                drawSpriteRotated(g, cache_.knobPedal(), dest, angle);
            if (lr.getWidth() > 0.0f && lr.getHeight() > 0.0f)
            {
                const auto hdest = lr.expanded(lr.getWidth() * 0.125f, lr.getHeight() * 0.25f);
                drawAtlasFrame(g, cache_.voicingHighlightAtlas(), choice, 3, hdest, 1.0f);
            }
        }
    }

    // Footswitches.
    for (int i = 0; i < 2; ++i)
    {
        const auto& f = layout_.footswitches[static_cast<size_t>(i)];
        const bool pressed = pressedFootswitch_ == i;
        const float d = f.diameter * (pressed ? 0.955f : 1.0f);
        const float dy = pressed ? 1.1f : 0.0f;
        const juce::Rectangle<float> dest(f.center.x - d * 0.5f,
                                          f.center.y - d * 0.5f + dy, d, d);
        if (! dest.expanded(4.0f).intersects(clipCanvas))
            continue;
        drawSpriteAlpha(g, cache_.fsButton(), dest, pressed ? 0.84f : 1.0f);
    }

    // Procedural glass LEDs over the unified unlit lens assets.
    for (int i = 0; i < 2; ++i)
    {
        const auto& led = layout_.leds[static_cast<size_t>(i)];
        const float bright = juce::jlimit(0.0f, 1.0f, i == 0 ? chamberLed_ : aetherLed_);
        if (bright <= 0.01f)
            continue;
        const float r = led.diameter * 0.5f;
        const float cx = led.center.x;
        const float cy = led.center.y;
        const float rr = r * 3.0f;
        if (! juce::Rectangle<float>(cx - rr, cy - rr, rr * 2.0f, rr * 2.0f)
                 .intersects(clipCanvas))
            continue;
        const auto col = led.color;
        juce::ColourGradient halo(col.withAlpha(0.42f * bright), cx, cy,
                                  col.withAlpha(0.0f), cx + rr, cy, true);
        g.setGradientFill(halo);
        g.fillEllipse(cx - rr, cy - rr, rr * 2.0f, rr * 2.0f);
        g.setColour(col.withAlpha(0.90f * bright));
        g.fillEllipse(cx - r * 0.66f, cy - r * 0.66f, r * 1.32f, r * 1.32f);
        g.setColour(juce::Colours::white.withAlpha(0.78f * bright));
        g.fillEllipse(cx - r * 0.30f, cy - r * 0.34f, r * 0.55f, r * 0.50f);
    }

    if (dragKnob_ >= 0)
        drawReadout(g, dragKnob_);
    else if (hoverKnob_ >= 0)
        drawReadout(g, hoverKnob_);
}

void PedalControls::mouseMove(const juce::MouseEvent& e)
{
    mouseBase_ = toBase(e.position);
    const int k = knobAt(mouseBase_);
    if (k != hoverKnob_)
    {
        const int old = hoverKnob_;
        hoverKnob_ = k;
        juce::Rectangle<int> dirty;
        if (old >= 0) dirty = dirty.getUnion(knobDirtyPx(old, true));
        if (k >= 0) dirty = dirty.getUnion(knobDirtyPx(k, true));
        if (! dirty.isEmpty()) markDirty(dirty);
    }
}

void PedalControls::mouseExit(const juce::MouseEvent&)
{
    mouseBase_ = { -1000.0f, -1000.0f };
    if (hoverKnob_ != -1)
    {
        const int old = hoverKnob_;
        hoverKnob_ = -1;
        markDirty(knobDirtyPx(old, true));
    }
}

void PedalControls::mouseDown(const juce::MouseEvent& e)
{
    mouseBase_ = toBase(e.position);
    if (e.mods.isPopupMenu())
    {
        int idx = -1;
        const int hk = knobAt(mouseBase_);
        if (hk >= 0)
            idx = findParamIndex(layout_.mainKnobs[static_cast<size_t>(hk)].id.toRawUTF8());
        else if (inHarmonyHit(mouseBase_))
            idx = findParamIndex("CORE_HARMONY");
        else if (inVoicingHit(mouseBase_))
            idx = findParamIndex("CORE_VOICING");
        else
        {
            const int fs = footswitchAt(mouseBase_);
            if (fs >= 0)
                idx = findParamIndex(layout_.footswitches[static_cast<size_t>(fs)].param.toRawUTF8());
        }
        if (idx >= 0 && onParamContextMenu)
            onParamContextMenu(idx, this);
        return;
    }
    if (onWake)
        onWake();
    const int k = knobAt(mouseBase_);
    if (k >= 0)
    {
        dragKnob_ = k;
        dragStartNorm_ = normalised(layout_.mainKnobs[static_cast<size_t>(k)].id);
        dragStartY_ = mouseBase_.y;
        beginGesture(layout_.mainKnobs[static_cast<size_t>(k)].id);
        markDirty(knobDirtyPx(k, true));
        return;
    }
    if (inHarmonyHit(mouseBase_))
    {
        const int zone = harmonyIndexFromPoint(mouseBase_);
        const int target = zone == harmonyIndex_ ? (harmonyIndex_ + 1) % 3 : zone;
        setChoice("CORE_HARMONY", target);
        syncHarmonyState();
        markDirty(canvasToPx(layout_.harmonyDrawRect.toFloat().expanded(6.0f)));
        return;
    }
    if (inVoicingHit(mouseBase_))
    {
        // Direct hit on a baked label selects that voicing; otherwise cycle.
        bool selected = false;
        for (int i = 0; i < 3; ++i)
        {
            if (layout_.voicing[static_cast<size_t>(i)].labelRect.toFloat().expanded(3.0f)
                    .contains(mouseBase_))
            {
                setChoice("CORE_VOICING", i);
                selected = true;
                break;
            }
        }
        if (! selected)
            cycleChoice("CORE_VOICING", 1);
        draggingVoicing_ = true;
        choiceDragAccum_ = 0.0f;
        juce::Rectangle<float> varea(layout_.voicingCenter.x - layout_.voicingDiameter * 0.5f - 13.0f,
                                     layout_.voicingCenter.y - layout_.voicingDiameter * 0.5f - 13.0f,
                                     layout_.voicingDiameter + 26.0f,
                                     layout_.voicingDiameter + 26.0f);
        for (const auto& v : layout_.voicing)
            if (v.labelRect.w > 0.0f && v.labelRect.h > 0.0f)
                varea = varea.getUnion(v.labelRect.toFloat().expanded(4.0f));
        markDirty(canvasToPx(varea));
        return;
    }
    const int fs = footswitchAt(mouseBase_);
    if (fs >= 0)
    {
        pressedFootswitch_ = fs;
        const auto& f = layout_.footswitches[static_cast<size_t>(fs)];
        markDirty(canvasToPx({ f.center.x - f.diameter * 0.5f - 5.0f,
                               f.center.y - f.diameter * 0.5f - 5.0f,
                               f.diameter + 10.0f, f.diameter + 12.0f }));
    }
}

void PedalControls::mouseDrag(const juce::MouseEvent& e)
{
    mouseBase_ = toBase(e.position);
    if (dragKnob_ >= 0)
    {
        const auto& id = layout_.mainKnobs[static_cast<size_t>(dragKnob_)].id;
        const float fine = (e.mods.isShiftDown() || e.mods.isCtrlDown()) ? 0.2f : 1.0f;
        const float delta = (dragStartY_ - mouseBase_.y) / 180.0f * fine;
        setNormalised(id, dragStartNorm_ + delta);
        markDirty(knobDirtyPx(dragKnob_, true));
        return;
    }
    if (draggingVoicing_)
    {
        choiceDragAccum_ += (dragStartY_ - mouseBase_.y);
        dragStartY_ = mouseBase_.y;
        bool changed = false;
        while (choiceDragAccum_ >= 26.0f)
        {
            choiceDragAccum_ -= 26.0f;
            cycleChoice("CORE_VOICING", 1);
            changed = true;
        }
        while (choiceDragAccum_ <= -26.0f)
        {
            choiceDragAccum_ += 26.0f;
            cycleChoice("CORE_VOICING", -1);
            changed = true;
        }
        if (changed)
        {
            juce::Rectangle<float> varea(layout_.voicingCenter.x - layout_.voicingDiameter * 0.5f - 13.0f,
                                         layout_.voicingCenter.y - layout_.voicingDiameter * 0.5f - 13.0f,
                                         layout_.voicingDiameter + 26.0f,
                                         layout_.voicingDiameter + 26.0f);
            for (const auto& v : layout_.voicing)
                if (v.labelRect.w > 0.0f && v.labelRect.h > 0.0f)
                    varea = varea.getUnion(v.labelRect.toFloat().expanded(4.0f));
            markDirty(canvasToPx(varea));
        }
        return;
    }
    if (pressedFootswitch_ >= 0)
    {
        const int now = footswitchAt(mouseBase_);
        if (now != pressedFootswitch_)
        {
            const int old = pressedFootswitch_;
            pressedFootswitch_ = now;
            juce::Rectangle<int> dirty;
            for (int idx : { old, now })
                if (idx >= 0)
                {
                    const auto& f = layout_.footswitches[static_cast<size_t>(idx)];
                    dirty = dirty.getUnion(canvasToPx({ f.center.x - f.diameter * 0.5f - 5.0f,
                                                        f.center.y - f.diameter * 0.5f - 5.0f,
                                                        f.diameter + 10.0f, f.diameter + 12.0f }));
                }
            if (! dirty.isEmpty()) markDirty(dirty);
        }
    }
}

void PedalControls::mouseUp(const juce::MouseEvent& e)
{
    mouseBase_ = toBase(e.position);
    if (dragKnob_ >= 0)
    {
        const int k = dragKnob_;
        endGesture(layout_.mainKnobs[static_cast<size_t>(k)].id);
        dragKnob_ = -1;
        markDirty(knobDirtyPx(k, true));
    }
    if (draggingVoicing_)
        draggingVoicing_ = false;
    if (pressedFootswitch_ >= 0)
    {
        const int fs = pressedFootswitch_;
        pressedFootswitch_ = -1;
        if (footswitchAt(mouseBase_) == fs)
        {
            const auto& id = layout_.footswitches[static_cast<size_t>(fs)].param;
            if (auto* p = param(id))
            {
                const bool cur = p->getValue() >= 0.5f;
                p->beginChangeGesture();
                p->setValueNotifyingHost(cur ? 0.0f : 1.0f);
                p->endChangeGesture();
            }
        }
        const auto& f = layout_.footswitches[static_cast<size_t>(fs)];
        markDirty(canvasToPx({ f.center.x - f.diameter * 0.5f - 5.0f,
                               f.center.y - f.diameter * 0.5f - 5.0f,
                               f.diameter + 10.0f, f.diameter + 12.0f }));
    }
}

void PedalControls::mouseDoubleClick(const juce::MouseEvent& e)
{
    mouseBase_ = toBase(e.position);
    const int k = knobAt(mouseBase_);
    if (k < 0)
    {
        if (inHarmonyHit(mouseBase_))
        {
            if (auto* p = param("CORE_HARMONY"))
            {
                const int def = juce::jlimit(0, 2, juce::roundToInt(
                    p->convertFrom0to1(p->getDefaultValue())));
                setChoice("CORE_HARMONY", def);
                syncHarmonyState();
                markDirty(canvasToPx(layout_.harmonyDrawRect.toFloat().expanded(6.0f)));
            }
        }
        return;
    }
    const auto& id = layout_.mainKnobs[static_cast<size_t>(k)].id;
    const int idx = findParamIndex(id.toRawUTF8());
    if (idx < 0)
        return;
    if (auto* p = param(id))
    {
        p->beginChangeGesture();
        p->setValueNotifyingHost(
            p->convertTo0to1(kParamSpecs[static_cast<size_t>(idx)].defaultValue));
        p->endChangeGesture();
    }
    markDirty(knobDirtyPx(k, true));
}

// ---------------------------------------------------------------------------
// BottomConsoleBar
// ---------------------------------------------------------------------------
BottomConsoleBar::BottomConsoleBar(const SpriteMipCache& cache, const UiLayout& layout,
                                   juce::AudioProcessorValueTreeState& apvts,
                                   VesperaAudioProcessor& processor)
    : cache_(cache), layout_(layout), apvts_(apvts), processor_(processor)
{
}

void BottomConsoleBar::markDirty(juce::Rectangle<int> area)
{
    area = area.getIntersection(getLocalBounds());
    if (area.isEmpty())
        return;
    lastDirty_.clear();
    lastDirty_.add(area);
    repaint(area);
}

juce::Rectangle<int> BottomConsoleBar::canvasToPx(juce::Rectangle<float> r) const noexcept
{
    const float sx = scaleX(*this, layout_), sy = scaleY(*this, layout_);
    return juce::Rectangle<float>(r.getX() * sx, r.getY() * sy, r.getWidth() * sx,
                                  r.getHeight() * sy)
        .getSmallestIntegerContainer().expanded(1).getIntersection(getLocalBounds());
}

juce::Rectangle<int> BottomConsoleBar::jackDirtyPx(int jackIndex, bool withReadout) const noexcept
{
    if (jackIndex < 0 || jackIndex > 1)
        return {};
    const auto center = jackIndex == 0 ? layout_.mixCenter : layout_.outCenter;
    const float d = layout_.jackKnobDiameter;
    const float pad = 13.0f;
    juce::Rectangle<float> area(center.x - d * 0.5f - pad, center.y - d * 0.5f - pad,
                                d + pad * 2.0f, d + pad * 2.0f);
    if (withReadout)
        area = area.getUnion({ center.x - 32.0f, center.y - 58.0f, 64.0f, 26.0f });
    return canvasToPx(area);
}

juce::Point<float> BottomConsoleBar::toBase(juce::Point<float> p) const noexcept
{
    const float s = scaleX(*this, layout_);
    return s > 0.0f ? p / s : p;
}

juce::RangedAudioParameter* BottomConsoleBar::param(const juce::String& id) const noexcept
{
    return apvts_.getParameter(id);
}

float BottomConsoleBar::normalised(const juce::String& id) const noexcept
{
    auto* raw = apvts_.getRawParameterValue(id);
    auto* p = param(id);
    if (raw == nullptr || p == nullptr)
        return 0.0f;
    return juce::jlimit(0.0f, 1.0f, p->convertTo0to1(raw->load()));
}

void BottomConsoleBar::setNormalised(const juce::String& id, float norm)
{
    if (auto* p = param(id))
        p->setValueNotifyingHost(juce::jlimit(0.0f, 1.0f, norm));
}

void BottomConsoleBar::beginGesture(const juce::String& id)
{
    if (auto* p = param(id))
        p->beginChangeGesture();
}

void BottomConsoleBar::endGesture(const juce::String& id)
{
    if (auto* p = param(id))
        p->endChangeGesture();
}

int BottomConsoleBar::jackAt(juce::Point<float> p) const noexcept
{
    const float r = layout_.jackKnobDiameter * 0.5f + 4.0f;
    auto test = [&](juce::Point<float> c)
    {
        const float dx = p.x - c.x;
        const float dy = p.y - c.y;
        return dx * dx + dy * dy <= r * r;
    };
    if (test(layout_.mixCenter)) return 0;
    if (test(layout_.outCenter)) return 1;
    return -1;
}

bool BottomConsoleBar::inMixLock(juce::Point<float> p) const noexcept
{
    return layout_.mixLockClick.contains(p.x, p.y);
}

bool BottomConsoleBar::inAdvanced(juce::Point<float> p) const noexcept
{
    return layout_.advancedBBox.contains(p.x, p.y);
}

bool BottomConsoleBar::hitTest(int x, int y)
{
    if (! isVisible())
        return false;
    const auto p = toBase(juce::Point<float>(static_cast<float>(x), static_cast<float>(y)));
    return jackAt(p) >= 0 || inMixLock(p) || inAdvanced(p);
}

void BottomConsoleBar::setAdvancedPanelOpen(bool open) noexcept
{
    if (advancedPanelOpen_ == open)
        return;
    advancedPanelOpen_ = open;
    if (getWidth() > 0 && getHeight() > 0)
    {
        const auto px = canvasToPx(layout_.advancedGlowRect.toFloat().getUnion(layout_.advancedBBox.toFloat()).expanded(2.0f));
        if (! px.isEmpty())
            repaint(px);
    }
}

juce::String BottomConsoleBar::getTooltip()
{
    const auto p = mouseBase_;
    if (inMixLock(p))
        return "Mix-Lock: keep SYS_MIX when switching presets";
    if (inAdvanced(p))
        return advancedPanelOpen_ ? "Close Advanced Panel" : "Open Advanced Panel";
    return {};
}

void BottomConsoleBar::drawReadout(juce::Graphics& g, int jackIndex) const
{
    const juce::String id = jackIndex == 0 ? "SYS_MIX" : "SYS_OUTPUT";
    const int idx = findParamIndex(id.toRawUTF8());
    if (idx < 0)
        return;
    const auto& spec = kParamSpecs[static_cast<size_t>(idx)];
    auto* raw = apvts_.getRawParameterValue(id);
    const float value = raw != nullptr ? raw->load() : spec.defaultValue;
    const auto center = jackIndex == 0 ? layout_.mixCenter : layout_.outCenter;
    // Compact value-only readout: MIX/OUT names are already baked on the console.
    const juce::Rectangle<float> box(center.x - 30.0f, center.y - 56.0f, 60.0f, 22.0f);
    g.setColour(juce::Colour(0xF0151311));
    g.fillRoundedRectangle(box, 5.0f);
    g.setColour(layout_.brass.withAlpha(0.75f));
    g.drawRoundedRectangle(box, 5.0f, 1.0f);
    drawFormattedValue(g, spec, value, box, layout_.ivory, 11.0f);
}

void BottomConsoleBar::paint(juce::Graphics& g)
{
    const juce::Rectangle<float> clipCanvas = clipCanvasFromGraphics(g, *this, layout_);
    const juce::Graphics::ScopedSaveState save(g);
    beginScaled(g, *this, layout_);

    const float d = layout_.jackKnobDiameter;
    const juce::Point<float> centres[2] = { layout_.mixCenter, layout_.outCenter };
    const char* ids[2] = { "SYS_MIX", "SYS_OUTPUT" };
    for (int i = 0; i < 2; ++i)
    {
        const juce::Rectangle<float> dest(centres[i].x - d * 0.5f, centres[i].y - d * 0.5f, d, d);
        if (! dest.expanded(18.0f).intersects(clipCanvas))
            continue;
        const float norm = normalised(ids[i]);
        const float angle = (-135.0f + 270.0f * norm) * kPi / 180.0f;
        if (cache_.shadowsEnabled() && cache_.knobBrassShadow().isValid())
            drawSpriteAlpha(g, cache_.knobBrassShadow(),
                            { centres[i].x - 48.0f, centres[i].y - 48.0f, 96.0f, 96.0f }, 1.0f);
        if (hoverJack_ == i || dragJack_ == i)
            drawSoftKnobHalo(g, centres[i], d * 0.5f,
                             dragJack_ == i ? 0.20f : 0.16f, 33.0f,
                             layout_.honey, layout_.champagne);
        if (cache_.knobBrassMip().isValid())
            drawSpriteRotatedFast(g, cache_.knobBrassMip(), dest, angle);
        else
            drawSpriteRotated(g, cache_.knobBrass(), dest, angle);
    }

    // Mix-Lock padlock icon (direct opacity, no transparency layer).
    {
        const auto zone = layout_.mixLockClick.toFloat();
        if (zone.expanded(4.0f).intersects(clipCanvas))
        {
            if (mixLockHover_)
            {
                g.setColour(layout_.brass.withAlpha(0.14f));
                g.fillRoundedRectangle(zone, 4.0f);
            }
            const bool locked = processor_.mixLocked();
            const auto& img = cache_.icon(locked ? "lock_closed" : "lock_open");
            const juce::Image& fallback = cache_.icon("mix_lock");
            const juce::Image& use = img.isValid() ? img : fallback;
            const float lw = layout_.mixLockBBox.w > 0.0f ? layout_.mixLockBBox.w : 20.0f;
            const float lh = layout_.mixLockBBox.h > 0.0f ? layout_.mixLockBBox.h : 20.0f;
            drawSpriteCentred(g, use,
                              juce::Rectangle<float>(layout_.mixLockCenter.x - lw * 0.5f,
                                                     layout_.mixLockCenter.y - lh * 0.5f,
                                                     lw, lh), 0.60f);
        }
    }

    // ADVANCED word: baked multi-radius glyph glow + mask (zero alpha at all 4 borders).
    if ((advancedHover_ || advancedPressed_)
        && layout_.advancedGlowRect.toFloat().expanded(2.0f).intersects(clipCanvas))
    {
        const auto glowRect = layout_.advancedGlowRect.toFloat();
        const float glowA = advancedPressed_ ? 0.55f : 0.42f;
        const float maskA = advancedPressed_ ? 0.55f : 0.38f;
        if (cache_.advancedWordGlow().isValid())
            drawSpriteAlpha(g, cache_.advancedWordGlow(), glowRect, glowA);
        if (cache_.advancedWordMask().isValid())
            drawSpriteAlpha(g, cache_.advancedWordMask(), glowRect, maskA);
    }

    if (dragJack_ >= 0)
        drawReadout(g, dragJack_);
    else if (hoverJack_ >= 0)
        drawReadout(g, hoverJack_);
}

void BottomConsoleBar::mouseMove(const juce::MouseEvent& e)
{
    mouseBase_ = toBase(e.position);
    const int j = jackAt(mouseBase_);
    const bool ml = inMixLock(mouseBase_);
    const bool ah = inAdvanced(mouseBase_);
    if (j != hoverJack_ || ml != mixLockHover_ || ah != advancedHover_)
    {
        const int oldJ = hoverJack_;
        const bool oldMl = mixLockHover_, oldAh = advancedHover_;
        hoverJack_ = j;
        mixLockHover_ = ml;
        advancedHover_ = ah;
        juce::Rectangle<int> dirty;
        if (oldJ >= 0) dirty = dirty.getUnion(jackDirtyPx(oldJ, true));
        if (j >= 0) dirty = dirty.getUnion(jackDirtyPx(j, true));
        if (oldMl || ml) dirty = dirty.getUnion(canvasToPx(layout_.mixLockClick.toFloat().expanded(4.0f)));
        if (oldAh || ah) dirty = dirty.getUnion(canvasToPx(layout_.advancedGlowRect.toFloat().getUnion(layout_.advancedBBox.toFloat()).expanded(2.0f)));
        if (! dirty.isEmpty()) markDirty(dirty);
    }
}

void BottomConsoleBar::mouseExit(const juce::MouseEvent&)
{
    mouseBase_ = { -1000.0f, -1000.0f };
    const int oldJ = hoverJack_;
    const bool oldMl = mixLockHover_, oldAh = advancedHover_;
    hoverJack_ = -1;
    mixLockHover_ = false;
    advancedHover_ = false;
    juce::Rectangle<int> dirty;
    if (oldJ >= 0) dirty = dirty.getUnion(jackDirtyPx(oldJ, true));
    if (oldMl) dirty = dirty.getUnion(canvasToPx(layout_.mixLockClick.toFloat().expanded(4.0f)));
    if (oldAh) dirty = dirty.getUnion(canvasToPx(layout_.advancedGlowRect.toFloat().getUnion(layout_.advancedBBox.toFloat()).expanded(2.0f)));
    if (! dirty.isEmpty()) markDirty(dirty);
}

void BottomConsoleBar::mouseDown(const juce::MouseEvent& e)
{
    mouseBase_ = toBase(e.position);
    if (e.mods.isPopupMenu())
    {
        const int j = jackAt(mouseBase_);
        if (j >= 0 && onParamContextMenu)
            onParamContextMenu(findParamIndex(j == 0 ? "SYS_MIX" : "SYS_OUTPUT"), this);
        return;
    }
    if (onWake)
        onWake();
    const int j = jackAt(mouseBase_);
    if (j >= 0)
    {
        dragJack_ = j;
        dragStartNorm_ = normalised(j == 0 ? "SYS_MIX" : "SYS_OUTPUT");
        dragStartY_ = mouseBase_.y;
        beginGesture(j == 0 ? "SYS_MIX" : "SYS_OUTPUT");
        markDirty(jackDirtyPx(j, true));
        return;
    }
    if (inMixLock(mouseBase_))
    {
        processor_.setMixLocked(! processor_.mixLocked());
        markDirty(canvasToPx(layout_.mixLockClick.toFloat().expanded(4.0f)));
        return;
    }
    if (inAdvanced(mouseBase_))
    {
        advancedPressed_ = true;
        markDirty(canvasToPx(layout_.advancedGlowRect.toFloat().getUnion(layout_.advancedBBox.toFloat()).expanded(2.0f)));
        if (onAdvancedClicked)
            onAdvancedClicked();
    }
}

void BottomConsoleBar::mouseDrag(const juce::MouseEvent& e)
{
    mouseBase_ = toBase(e.position);
    if (dragJack_ < 0)
        return;
    const juce::String id = dragJack_ == 0 ? "SYS_MIX" : "SYS_OUTPUT";
    const float fine = (e.mods.isShiftDown() || e.mods.isCtrlDown()) ? 0.2f : 1.0f;
    const float delta = (dragStartY_ - mouseBase_.y) / 180.0f * fine;
    setNormalised(id, dragStartNorm_ + delta);
    markDirty(jackDirtyPx(dragJack_, true));
}

void BottomConsoleBar::mouseUp(const juce::MouseEvent& e)
{
    mouseBase_ = toBase(e.position);
    if (dragJack_ >= 0)
    {
        const int j = dragJack_;
        endGesture(j == 0 ? "SYS_MIX" : "SYS_OUTPUT");
        dragJack_ = -1;
        markDirty(jackDirtyPx(j, true));
    }
    if (advancedPressed_)
    {
        advancedPressed_ = false;
        markDirty(canvasToPx(layout_.advancedGlowRect.toFloat().getUnion(layout_.advancedBBox.toFloat()).expanded(2.0f)));
    }
}

void BottomConsoleBar::mouseDoubleClick(const juce::MouseEvent& e)
{
    mouseBase_ = toBase(e.position);
    const int j = jackAt(mouseBase_);
    if (j < 0)
        return;
    const juce::String id = j == 0 ? "SYS_MIX" : "SYS_OUTPUT";
    const int idx = findParamIndex(id.toRawUTF8());
    if (idx < 0)
        return;
    if (auto* p = param(id))
    {
        p->beginChangeGesture();
        p->setValueNotifyingHost(
            p->convertTo0to1(kParamSpecs[static_cast<size_t>(idx)].defaultValue));
        p->endChangeGesture();
    }
    markDirty(jackDirtyPx(j, true));
}

// ---------------------------------------------------------------------------
// SavePresetOverlay
// ---------------------------------------------------------------------------
SavePresetOverlay::SavePresetOverlay(const UiLayout& layout) : layout_(layout)
{
    setWantsKeyboardFocus(true);
    setInterceptsMouseClicks(true, false);

    editor_.setMultiLine(false);
    editor_.setReturnKeyStartsNewLine(false);
    editor_.setInputRestrictions(64);
    editor_.setFont(VesperaLookAndFeel::uiFont(13.0f));
    editor_.setJustification(juce::Justification::centredLeft);
    editor_.setColour(juce::TextEditor::backgroundColourId, juce::Colour(0xFF0F0D0B));
    editor_.setColour(juce::TextEditor::textColourId, layout_.ivory);
    editor_.setColour(juce::TextEditor::outlineColourId, layout_.brassDark.withAlpha(0.85f));
    editor_.setColour(juce::TextEditor::focusedOutlineColourId, layout_.honey.withAlpha(0.90f));
    editor_.setColour(juce::TextEditor::highlightColourId, layout_.honey.withAlpha(0.25f));
    editor_.setColour(juce::TextEditor::highlightedTextColourId, layout_.champagne);
    editor_.setColour(juce::CaretComponent::caretColourId, layout_.honey);
    editor_.setBorder(juce::BorderSize<int>(4, 7, 4, 7));
    editor_.onReturnKey = [this] { commitSave(); };
    editor_.onEscapeKey = [this] { cancel(); };
    addAndMakeVisible(editor_);
}

juce::Rectangle<float> SavePresetOverlay::cardRect() const noexcept
{
    return { 260.0f, 220.0f, 440.0f, 180.0f };
}

juce::Rectangle<float> SavePresetOverlay::editorRect() const noexcept
{
    return { 284.0f, 298.0f, 392.0f, 30.0f };
}

juce::Rectangle<float> SavePresetOverlay::cancelButtonRect() const noexcept
{
    return { 430.0f, 352.0f, 104.0f, 28.0f };
}

juce::Rectangle<float> SavePresetOverlay::saveButtonRect() const noexcept
{
    return { 546.0f, 352.0f, 104.0f, 28.0f };
}

juce::Rectangle<int> SavePresetOverlay::canvasToPx(juce::Rectangle<float> r) const noexcept
{
    const float sx = scaleX(*this, layout_), sy = scaleY(*this, layout_);
    return juce::Rectangle<float>(r.getX() * sx, r.getY() * sy, r.getWidth() * sx,
                                  r.getHeight() * sy).getSmallestIntegerContainer();
}

juce::Point<float> SavePresetOverlay::toBase(juce::Point<float> p) const noexcept
{
    const float sx = scaleX(*this, layout_), sy = scaleY(*this, layout_);
    return { sx > 0.0f ? p.x / sx : p.x, sy > 0.0f ? p.y / sy : p.y };
}

void SavePresetOverlay::resized()
{
    editor_.setBounds(canvasToPx(editorRect()));
}

void SavePresetOverlay::prepareForShow(const juce::String& defaultName)
{
    juce::String name = defaultName.trim().substring(0, 64);
    editor_.setText(name, false);
    editor_.selectAll();
    cancelHover_ = false;
    saveHover_ = false;
    resized();
    repaint();
}

juce::String SavePresetOverlay::textForTest() const
{
    return editor_.getText();
}

void SavePresetOverlay::setTextForTest(const juce::String& text)
{
    editor_.setText(text.substring(0, 64), false);
}

void SavePresetOverlay::commitSave()
{
    const auto name = editor_.getText().trim();
    if (name.isEmpty())
        return;
    if (onSave)
        onSave(name);
}

void SavePresetOverlay::cancel()
{
    if (onCancel)
        onCancel();
}

void SavePresetOverlay::paint(juce::Graphics& g)
{
    const juce::Graphics::ScopedSaveState save(g);
    beginScaled(g, *this, layout_);

    g.setColour(juce::Colours::black.withAlpha(0.58f));
    g.fillRect(juce::Rectangle<float>(0.0f, 0.0f, layout_.canvasW, layout_.canvasH));

    const auto card = cardRect();
    g.setColour(juce::Colour(0xF8181512));
    g.fillRoundedRectangle(card, 10.0f);
    g.setColour(layout_.brass.withAlpha(0.92f));
    g.drawRoundedRectangle(card.reduced(0.8f), 10.0f, 1.5f);
    g.setColour(layout_.brassDark.withAlpha(0.50f));
    g.drawRoundedRectangle(card.reduced(6.0f), 6.5f, 0.8f);

    g.setColour(layout_.ivory);
    g.setFont(VesperaLookAndFeel::displayFont(25.0f));
    g.drawFittedText("SAVE PRESET", juce::Rectangle<float>(card.getX() + 24.0f,
                                                           card.getY() + 16.0f,
                                                           card.getWidth() - 48.0f, 30.0f)
                         .toNearestInt(), juce::Justification::centred, 1, 0.85f);

    g.setColour(layout_.brass.withAlpha(0.85f));
    g.setFont(VesperaLookAndFeel::boldFont(10.0f).withExtraKerningFactor(0.06f));
    g.drawFittedText("PRESET NAME", juce::Rectangle<float>(284.0f, 276.0f, 392.0f, 16.0f)
                         .toNearestInt(), juce::Justification::centredLeft, 1, 0.85f);

    auto drawButton = [&](juce::Rectangle<float> r, const juce::String& label, bool hover,
                          bool primary)
    {
        const auto base = primary ? layout_.brassDark.withAlpha(0.40f)
                                  : juce::Colour(0xFF26211B);
        g.setColour(hover ? base.brighter(0.18f) : base);
        g.fillRoundedRectangle(r, 6.0f);
        g.setColour((primary ? layout_.honey : layout_.brass).withAlpha(hover ? 0.95f : 0.72f));
        g.drawRoundedRectangle(r.reduced(0.7f), 6.0f, 1.2f);
        g.setColour(primary ? layout_.champagne : layout_.ivory);
        g.setFont(VesperaLookAndFeel::boldFont(11.0f));
        g.drawFittedText(label, r.reduced(8.0f, 3.0f).toNearestInt(),
                         juce::Justification::centred, 1, 0.82f);
    };
    drawButton(cancelButtonRect(), "Cancel", cancelHover_, false);
    drawButton(saveButtonRect(), "Save", saveHover_, true);
}

void SavePresetOverlay::mouseMove(const juce::MouseEvent& e)
{
    const auto p = toBase(e.position);
    const bool ch = cancelButtonRect().contains(p);
    const bool sh = saveButtonRect().contains(p);
    if (ch != cancelHover_ || sh != saveHover_)
    {
        cancelHover_ = ch;
        saveHover_ = sh;
        repaint();
    }
}

void SavePresetOverlay::mouseExit(const juce::MouseEvent&)
{
    if (cancelHover_ || saveHover_)
    {
        cancelHover_ = false;
        saveHover_ = false;
        repaint();
    }
}

void SavePresetOverlay::mouseDown(const juce::MouseEvent& e)
{
    const auto p = toBase(e.position);
    if (cancelButtonRect().contains(p))
    {
        cancel();
        return;
    }
    if (saveButtonRect().contains(p))
    {
        commitSave();
        return;
    }
    if (! cardRect().contains(p))
    {
        cancel();
        return;
    }
    editor_.grabKeyboardFocus();
}

bool SavePresetOverlay::keyPressed(const juce::KeyPress& key)
{
    if (key == juce::KeyPress::escapeKey)
    {
        cancel();
        return true;
    }
    if (key == juce::KeyPress::returnKey)
    {
        commitSave();
        return true;
    }
    return false;
}

// ---------------------------------------------------------------------------
// AboutOverlay
// ---------------------------------------------------------------------------
AboutOverlay::AboutOverlay(const UiLayout& layout) : layout_(layout)
{
    setWantsKeyboardFocus(true);
    setInterceptsMouseClicks(true, false);
}

void AboutOverlay::paint(juce::Graphics& g)
{
    const juce::Graphics::ScopedSaveState save(g);
    beginScaled(g, *this, layout_);

    g.setColour(juce::Colours::black.withAlpha(0.62f));
    g.fillRect(juce::Rectangle<float>(0.0f, 0.0f, layout_.canvasW, layout_.canvasH));

    const auto panel = layout_.aboutPanel.toFloat();
    // Museum card: obsidian body, warm graphite inner sheen, brass hairlines.
    g.setColour(juce::Colour(0xF51A1714));
    g.fillRoundedRectangle(panel, 12.0f);
    {
        juce::ColourGradient sheen(juce::Colour(0x221A1714), panel.getCentreX(), panel.getY(),
                                   juce::Colour(0x00151311), panel.getCentreX(), panel.getBottom(),
                                   false);
        g.setGradientFill(sheen);
        g.fillRoundedRectangle(panel.reduced(2.0f), 10.0f);
    }
    g.setColour(layout_.brass.withAlpha(0.92f));
    g.drawRoundedRectangle(panel.reduced(0.8f), 12.0f, 1.6f);
    g.setColour(layout_.brassDark.withAlpha(0.48f));
    g.drawRoundedRectangle(panel.reduced(8.0f), 8.0f, 0.8f);

    g.setColour(layout_.ivory);
    g.setFont(VesperaLookAndFeel::displayFont(34.0f));
    g.drawText(layout_.aboutTitle, layout_.aboutTitleRect.toFloat(),
               juce::Justification::centred, false);

    g.setColour(layout_.brass);
    g.setFont(VesperaLookAndFeel::uiFont(13.0f));
    g.drawText(layout_.aboutSubtitle, layout_.aboutSubtitleRect.toFloat(),
               juce::Justification::centred, false);

    const auto divider = layout_.aboutDividerRect.toFloat();
    {
        juce::ColourGradient dg(layout_.brass.withAlpha(0.0f), divider.getX(), divider.getCentreY(),
                                layout_.honey.withAlpha(0.95f), divider.getCentreX(), divider.getCentreY(),
                                false);
        g.setGradientFill(dg);
        g.fillRect(juce::Rectangle<float>(divider.getX(), divider.getY(),
                                          divider.getWidth() * 0.5f, divider.getHeight()));
        juce::ColourGradient dg2(layout_.honey.withAlpha(0.95f), divider.getCentreX(), divider.getCentreY(),
                                 layout_.brass.withAlpha(0.0f), divider.getRight(), divider.getCentreY(),
                                 false);
        g.setGradientFill(dg2);
        g.fillRect(juce::Rectangle<float>(divider.getCentreX(), divider.getY(),
                                          divider.getWidth() * 0.5f, divider.getHeight()));
    }

    g.setColour(layout_.ivory);
    g.setFont(VesperaLookAndFeel::uiFont(11.5f));
    g.drawFittedText(layout_.aboutDescription, layout_.aboutDescriptionRect.toFloat().toNearestInt(),
                     juce::Justification::centred, 1, 0.78f);

    g.setFont(VesperaLookAndFeel::uiFont(11.0f));
    for (size_t i = 0; i < layout_.aboutSpecs.size(); ++i)
    {
        const auto r = layout_.aboutSpecRects[i].toFloat();
        if (r.getWidth() <= 0.0f || layout_.aboutSpecs[i].isEmpty())
            continue;
        g.setColour(i == 0 ? layout_.honey : layout_.ivory.withAlpha(0.92f));
        g.drawFittedText(layout_.aboutSpecs[i], r.toNearestInt(),
                         juce::Justification::centred, 1, 0.78f);
    }

    g.setColour(layout_.brass);
    g.setFont(VesperaLookAndFeel::boldFont(10.5f));
    g.drawFittedText(layout_.aboutFooter, layout_.aboutFooterRect.toFloat().toNearestInt(),
                     juce::Justification::centred, 1, 0.8f);

    const auto close = layout_.aboutCloseRect.toFloat();
    g.setColour(juce::Colour(0xFF26211B));
    g.fillRoundedRectangle(close, 6.0f);
    g.setColour(layout_.brass.withAlpha(0.9f));
    g.drawRoundedRectangle(close.reduced(0.7f), 6.0f, 1.2f);
    g.setColour(layout_.ivory);
    g.setFont(VesperaLookAndFeel::boldFont(11.0f));
    g.drawFittedText(layout_.aboutCloseLabel, close.reduced(8.0f, 3.0f).toNearestInt(),
                     juce::Justification::centred, 1, 0.8f);
}

void AboutOverlay::mouseDown(const juce::MouseEvent&)
{
    if (onClose)
        onClose();
}

bool AboutOverlay::keyPressed(const juce::KeyPress& key)
{
    if (key == juce::KeyPress::escapeKey)
    {
        if (onClose)
            onClose();
        return true;
    }
    return false;
}

} // namespace vespera
