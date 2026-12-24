#include "advanced_drawer.h"

#include "plugin_processor.h"
#include "vespera_look_and_feel.h"

#include <cmath>
#include <memory>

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

juce::String noteNameAt(const UiLayout& layout, int index)
{
    return layout.advanced.astroNotes[static_cast<std::size_t>(
        juce::jlimit(0, 11, index))];
}

int keyTonic(const HarmonyTelemetry& tel) noexcept
{
    return juce::jlimit(0, 11, tel.key_index < 12 ? tel.key_index : tel.key_index - 12);
}

bool keyIsMinor(const HarmonyTelemetry& tel) noexcept
{
    return tel.key_index >= 12;
}

bool telemetryValid(const HarmonyTelemetry& tel) noexcept
{
    if ((tel.flags & 2u) != 0u)
        return true;
    for (int i = 0; i < 12; ++i)
        if (tel.chroma[i] > 0.005f || tel.g_str[i] > 0.005f)
            return true;
    return false;
}

bool telemetryDiffers(const HarmonyTelemetry& a, const HarmonyTelemetry& b) noexcept
{
    for (int i = 0; i < 12; ++i)
        if (std::abs(a.chroma[i] - b.chroma[i]) > 0.002f
            || std::abs(a.g_str[i] - b.g_str[i]) > 0.002f)
            return true;
    return std::abs(a.entropy - b.entropy) > 0.002f
           || std::abs(a.w_key - b.w_key) > 0.002f
           || std::abs(a.damper_gate - b.damper_gate) > 0.002f
           || a.key_index != b.key_index
           || a.flags != b.flags
           || a.harmony_mode != b.harmony_mode;
}

juce::String paramNameById(const char* id)
{
    const int idx = findParamIndex(id);
    return idx >= 0 ? juce::String(kParamSpecs[static_cast<std::size_t>(idx)].displayName)
                    : juce::String(id);
}
} // namespace

juce::String formatAdvancedValue(const UiAdvancedControl& control, float value)
{
    if (control.type == "Choice")
    {
        const int idx = juce::jlimit(0, juce::jmax(0, control.choices.size() - 1),
                                     juce::roundToInt(value));
        return control.choices.isEmpty() ? juce::String(idx) : control.choices[idx];
    }
    if (control.type == "Bool")
        return value >= 0.5f ? "ON" : "OFF";
    const auto& skew = control.skew;
    if (skew.contains("%"))
        return juce::String(juce::roundToInt(value)) + "%";
    if (skew.startsWith("s "))
        return juce::String(value, 1) + " s";
    if (skew.contains("Hz"))
        return juce::String(juce::roundToInt(value)) + " Hz";
    if (skew.contains("dB"))
        return (value >= 0.0f ? "+" : "") + juce::String(value, 1) + " dB";
    if (skew.contains("ct"))
        return juce::String(value, 1) + " ct";
    if (skew.contains("ms"))
        return juce::String(juce::roundToInt(value)) + " ms";
    if (skew.containsChar(0x00D7) || skew.contains("x"))
        return juce::String(value, 2) + juce::String::fromUTF8("\xC3\x97");
    return juce::String(value, 2);
}

// ---------------------------------------------------------------------------
// AdvancedControlCell
// ---------------------------------------------------------------------------
AdvancedControlCell::AdvancedControlCell(const SpriteMipCache& cache, const UiLayout& layout,
                                         const UiAdvancedControl& control,
                                         juce::AudioProcessorValueTreeState& apvts,
                                         VesperaAudioProcessor& processor)
    : cache_(cache), layout_(layout), control_(control), apvts_(apvts), processor_(processor)
{
    setInterceptsMouseClicks(true, false);
    setTooltip(control_.displayName + " - double-click default, Shift/Ctrl fine drag, right-click MIDI Learn");
}

juce::Point<float> AdvancedControlCell::toBase(juce::Point<float> p) const noexcept
{
    const float sx = scaleX(*this, layout_), sy = scaleY(*this, layout_);
    return { sx > 0.0f ? p.x / sx : p.x, sy > 0.0f ? p.y / sy : p.y };
}

juce::Rectangle<int> AdvancedControlCell::canvasToPx(juce::Rectangle<float> r) const noexcept
{
    const float sx = scaleX(*this, layout_), sy = scaleY(*this, layout_);
    return juce::Rectangle<float>(r.getX() * sx, r.getY() * sy, r.getWidth() * sx,
                                  r.getHeight() * sy)
        .getSmallestIntegerContainer().expanded(1).getIntersection(getLocalBounds());
}

juce::Rectangle<float> AdvancedControlCell::cellCanvasRect() const noexcept
{
    const auto c = control_.center;
    const float r = control_.knobRadius;
    juce::Rectangle<float> body(c.x - r - 13.0f, c.y - r - 13.0f,
                                (r + 13.0f) * 2.0f, (r + 13.0f) * 2.0f);
    if (control_.type == "Choice")
    {
        if (control_.id == "SYS_MIDI_CHANNEL")
            body = { c.x - 64.0f, c.y - 18.0f, 128.0f, 36.0f };
        else
            body = { c.x - 60.0f, c.y - 34.0f, 120.0f, 68.0f };
    }
    return body.getUnion(control_.labelRect.toFloat()).expanded(2.0f);
}

juce::RangedAudioParameter* AdvancedControlCell::param() const noexcept
{
    if (control_.paramIndex < 0)
        return nullptr;
    return apvts_.getParameter(kParamSpecs[static_cast<std::size_t>(control_.paramIndex)].id);
}

float AdvancedControlCell::normalised() const noexcept
{
    auto* raw = control_.paramIndex >= 0
                    ? apvts_.getRawParameterValue(
                          kParamSpecs[static_cast<std::size_t>(control_.paramIndex)].id)
                    : nullptr;
    auto* p = param();
    if (raw == nullptr || p == nullptr)
        return 0.0f;
    return juce::jlimit(0.0f, 1.0f, p->convertTo0to1(raw->load()));
}

void AdvancedControlCell::setNormalised(float norm)
{
    if (auto* p = param())
        p->setValueNotifyingHost(juce::jlimit(0.0f, 1.0f, norm));
}

void AdvancedControlCell::beginGesture()
{
    if (auto* p = param())
        p->beginChangeGesture();
}

void AdvancedControlCell::endGesture()
{
    if (auto* p = param())
        p->endChangeGesture();
}

void AdvancedControlCell::setChoice(int index)
{
    auto* p = param();
    if (p == nullptr)
        return;
    const int maxChoice = juce::jmax(0, control_.choices.size() - 1);
    const int clamped = juce::jlimit(0, maxChoice, index);
    p->beginChangeGesture();
    p->setValueNotifyingHost(p->convertTo0to1(static_cast<float>(clamped)));
    p->endChangeGesture();
    lastSeenNorm_ = -2.0f;
    markDirtyCell();
}

void AdvancedControlCell::cycleChoice(int delta)
{
    const int cur = juce::roundToInt(normalised() * static_cast<float>(
        juce::jmax(1, control_.choices.size() - 1)));
    setChoice(cur + delta);
}

void AdvancedControlCell::resetToDefault()
{
    if (auto* p = param())
    {
        p->beginChangeGesture();
        p->setValueNotifyingHost(p->convertTo0to1(control_.defaultValue));
        p->endChangeGesture();
    }
    lastSeenNorm_ = -2.0f;
    markDirtyCell();
}

void AdvancedControlCell::markDirtyCell()
{
    const auto px = canvasToPx(cellCanvasRect());
    if (px.isEmpty())
        return;
    lastDirty_.clear();
    lastDirty_.add(px);
    repaint(px);
}

void AdvancedControlCell::refreshValue()
{
    const float norm = normalised();
    if (std::abs(norm - lastSeenNorm_) > 1.0e-5f)
    {
        lastSeenNorm_ = norm;
        markDirtyCell();
    }
}

bool AdvancedControlCell::hitTest(int x, int y)
{
    if (! isVisible())
        return false;
    return cellCanvasRect().contains(toBase({ static_cast<float>(x), static_cast<float>(y) }));
}

juce::String AdvancedControlCell::getTooltip()
{
    const auto* spec = control_.paramIndex >= 0
                           ? &kParamSpecs[static_cast<std::size_t>(control_.paramIndex)] : nullptr;
    if (spec == nullptr)
        return control_.displayName;
    return control_.displayName + "  [" + juce::String(spec->rangeText) + ", default "
           + juce::String(spec->defaultText) + "]";
}

void AdvancedControlCell::paint(juce::Graphics& g)
{
    const auto clipCanvas = clipCanvasFromGraphics(g, *this, layout_);
    if (! cellCanvasRect().intersects(clipCanvas))
        return;
    const juce::Graphics::ScopedSaveState save(g);
    beginScaled(g, *this, layout_);

    const auto lr = control_.labelRect.toFloat();
    g.setColour(layout_.ivory);
    g.setFont(VesperaLookAndFeel::boldFont(10.5f));
    g.drawFittedText(control_.displayName.toUpperCase(), lr.toNearestInt(),
                     juce::Justification::centred, 1, 0.72f);

    if (control_.type == "Choice")
    {
        if (control_.id == "SYS_MIDI_CHANNEL")
            drawMidiChannel(g);
        else
            drawChoice(g);
    }
    else
    {
        drawFloat(g);
    }
}

void AdvancedControlCell::drawFloat(juce::Graphics& g) const
{
    const float norm = normalised();
    const auto c = control_.center;
    const float rKnob = control_.knobRadius;
    const float rArc = rKnob + 9.0f;
    const float angleDeg = -135.0f + 270.0f * norm;
    const float centreRad = (angleDeg - 90.0f) * kPi / 180.0f;

    // 12-tick brass scale arc (recessed, honey active pointer).
    for (int i = 0; i < 12; ++i)
    {
        const float a = (-90.0f - 135.0f + static_cast<float>(i) * (270.0f / 11.0f)) * kPi / 180.0f;
        const float inner = rArc - ((i % 3 == 0) ? 3.0f : 1.5f);
        const float outer = rArc + ((i % 3 == 0) ? 3.0f : 2.0f);
        const bool lit = static_cast<float>(i) / 11.0f <= norm + 0.02f;
        g.setColour(lit ? layout_.honey.withAlpha(0.92f) : layout_.brassDark.withAlpha(0.72f));
        g.drawLine(c.x + std::cos(a) * inner, c.y + std::sin(a) * inner,
                   c.x + std::cos(a) * outer, c.y + std::sin(a) * outer,
                   (i % 3 == 0) ? 1.35f : 0.9f);
    }
    g.setColour(layout_.honey.withAlpha(0.85f));
    g.drawLine(c.x + std::cos(centreRad) * (rKnob + 2.0f),
               c.y + std::sin(centreRad) * (rKnob + 2.0f),
               c.x + std::cos(centreRad) * (rArc + 3.0f),
               c.y + std::sin(centreRad) * (rArc + 3.0f), 1.5f);

    const juce::Rectangle<float> dest(c.x - rKnob, c.y - rKnob, rKnob * 2.0f, rKnob * 2.0f);
    const auto& img = cache_.knobBrassMip();
    if (img.isValid())
        drawSpriteRotatedFast(g, img, dest, angleDeg * kPi / 180.0f);

    const auto& spec = kParamSpecs[static_cast<std::size_t>(
        juce::jlimit(0, static_cast<int>(kParamCount) - 1, control_.paramIndex))];
    auto* raw = control_.paramIndex >= 0
                    ? apvts_.getRawParameterValue(spec.id) : nullptr;
    const float value = raw != nullptr ? raw->load() : control_.defaultValue;
    const auto vr = control_.valueRect.toFloat();
    g.setFont(VesperaLookAndFeel::uiFont(11.0f));
    g.setColour(layout_.honey);
    g.drawFittedText(formatAdvancedValue(control_, value), vr.toNearestInt(),
                     juce::Justification::centred, 1, 0.75f);
}

void AdvancedControlCell::drawChoice(juce::Graphics& g) const
{
    const int n = juce::jmax(1, control_.choices.size());
    const int cur = juce::jlimit(0, n - 1, juce::roundToInt(normalised()
                                                             * static_cast<float>(n - 1)));
    const auto c = control_.center;
    const float rowH = n <= 2 ? 17.0f : (n == 3 ? 15.0f : 13.0f);
    const float totalH = rowH * static_cast<float>(n);
    const juce::Rectangle<float> list(c.x - 58.0f, c.y - totalH * 0.5f + 4.0f, 116.0f, totalH);
    g.setColour(juce::Colour(0xE6100E0C));
    g.fillRoundedRectangle(list.expanded(3.0f, 4.0f), 5.0f);
    g.setColour(layout_.brassDark.withAlpha(0.72f));
    g.drawRoundedRectangle(list.expanded(3.0f, 4.0f).reduced(0.6f), 5.0f, 1.0f);
    for (int i = 0; i < n; ++i)
    {
        const juce::Rectangle<float> row(list.getX(), list.getY() + rowH * static_cast<float>(i),
                                         list.getWidth(), rowH);
        const bool active = i == cur;
        if (active)
        {
            g.setColour(layout_.honey.withAlpha(0.10f));
            g.fillRoundedRectangle(row.reduced(2.0f, 1.0f), 3.0f);
            g.setColour(layout_.honey);
            g.fillEllipse(row.getX() + 5.0f, row.getCentreY() - 2.0f, 4.0f, 4.0f);
        }
        g.setColour(active ? layout_.honey : layout_.ivory.withAlpha(0.66f));
        g.setFont(active ? VesperaLookAndFeel::boldFont(9.5f)
                         : VesperaLookAndFeel::uiFont(9.5f));
        g.drawFittedText(control_.choices[i],
                         row.withTrimmedLeft(12.0f).withTrimmedRight(4.0f).toNearestInt(),
                         juce::Justification::centred, 1, 0.68f);
    }
}

void AdvancedControlCell::drawMidiChannel(juce::Graphics& g) const
{
    const int cur = juce::jlimit(0, 16, juce::roundToInt(normalised() * 16.0f));
    const auto c = control_.center;
    const juce::Rectangle<float> cap(c.x - 60.0f, c.y - 15.0f, 120.0f, 30.0f);
    g.setColour(juce::Colour(0xEE100E0C));
    g.fillRoundedRectangle(cap, 15.0f);
    g.setColour(layout_.brass.withAlpha(0.72f));
    g.drawRoundedRectangle(cap.reduced(0.6f), 15.0f, 1.2f);
    auto arrow = [&](float ax, bool left)
    {
        juce::Path p;
        if (left)
            p.addTriangle(ax + 3.0f, c.y, ax - 3.0f, c.y - 4.5f, ax - 3.0f, c.y + 4.5f);
        else
            p.addTriangle(ax - 3.0f, c.y, ax + 3.0f, c.y - 4.5f, ax + 3.0f, c.y + 4.5f);
        g.setColour(layout_.brass);
        g.fillPath(p);
    };
    arrow(cap.getX() + 13.0f, true);
    arrow(cap.getRight() - 13.0f, false);
    g.setColour(layout_.ivory);
    g.setFont(VesperaLookAndFeel::boldFont(11.0f));
    g.drawFittedText(control_.choices.isEmpty() ? juce::String(cur) : control_.choices[cur],
                     cap.withTrimmedLeft(22.0f).withTrimmedRight(22.0f).toNearestInt(),
                     juce::Justification::centred, 1, 0.7f);
}

void AdvancedControlCell::mouseDown(const juce::MouseEvent& e)
{
    if (e.mods.isPopupMenu())
    {
        if (onParamContextMenu)
            onParamContextMenu(control_.paramIndex, this);
        return;
    }
    if (onWake)
        onWake();
    if (control_.type == "Choice")
    {
        const auto p = toBase(e.position);
        if (control_.id == "SYS_MIDI_CHANNEL")
        {
            const auto c = control_.center;
            const juce::Rectangle<float> cap(c.x - 60.0f, c.y - 15.0f, 120.0f, 30.0f);
            if (p.x < cap.getX() + 28.0f)
                cycleChoice(-1);
            else if (p.x > cap.getRight() - 28.0f)
                cycleChoice(1);
            else
                showChannelMenu();
            return;
        }
        const int n = juce::jmax(1, control_.choices.size());
        const float rowH = n <= 2 ? 17.0f : (n == 3 ? 15.0f : 13.0f);
        const float totalH = rowH * static_cast<float>(n);
        const float top = control_.center.y - totalH * 0.5f + 4.0f;
        const int idx = juce::jlimit(0, n - 1, static_cast<int>(std::floor((p.y - top) / rowH)));
        setChoice(idx);
        return;
    }
    dragging_ = true;
    dragStartY_ = toBase(e.position).y;
    dragStartNorm_ = normalised();
    beginGesture();
    markDirtyCell();
}

void AdvancedControlCell::mouseDrag(const juce::MouseEvent& e)
{
    if (! dragging_)
        return;
    const float fine = (e.mods.isShiftDown() || e.mods.isCtrlDown()) ? 0.2f : 1.0f;
    const float delta = (dragStartY_ - toBase(e.position).y) / 180.0f * fine;
    setNormalised(dragStartNorm_ + delta);
    lastSeenNorm_ = -2.0f;
    markDirtyCell();
}

void AdvancedControlCell::mouseUp(const juce::MouseEvent&)
{
    if (! dragging_)
        return;
    dragging_ = false;
    endGesture();
    markDirtyCell();
}

void AdvancedControlCell::mouseDoubleClick(const juce::MouseEvent& e)
{
    if (e.mods.isPopupMenu())
        return;
    resetToDefault();
}

void AdvancedControlCell::showChannelMenu()
{
    juce::PopupMenu menu;
    const int cur = juce::jlimit(0, 16, juce::roundToInt(normalised() * 16.0f));
    for (int i = 0; i < 17; ++i)
        menu.addItem(i + 1, control_.choices.isEmpty() ? juce::String(i) : control_.choices[i],
                     true, i == cur);
    juce::Component::SafePointer<AdvancedControlCell> safe(this);
    menu.showMenuAsync(juce::PopupMenu::Options().withTargetComponent(this),
                       [safe](int result)
                       {
                           if (safe == nullptr || result <= 0)
                               return;
                           safe->setChoice(result - 1);
                       });
}

// ---------------------------------------------------------------------------
// ChromaAstrolabe
// ---------------------------------------------------------------------------
ChromaAstrolabe::ChromaAstrolabe(const UiLayout& layout, VesperaAudioProcessor& processor)
    : layout_(layout), processor_(processor)
{
    setInterceptsMouseClicks(false, false);
}

juce::Rectangle<int> ChromaAstrolabe::panelPxRect() const noexcept
{
    const auto pr = layout_.advanced.rightPanelRect.toFloat();
    const float sx = scaleX(*this, layout_), sy = scaleY(*this, layout_);
    return juce::Rectangle<float>(pr.getX() * sx, pr.getY() * sy,
                                  pr.getWidth() * sx, pr.getHeight() * sy)
        .getSmallestIntegerContainer().expanded(2).getIntersection(getLocalBounds());
}

void ChromaAstrolabe::ensureStaticCache(juce::Graphics& g, float dpiScale)
{
    const int viewW = getWidth();
    const int viewH = getHeight();
    const auto pr = layout_.advanced.rightPanelRect.toFloat();
    const float sx = (layout_.canvasW > 0.0f) ? static_cast<float>(viewW) / layout_.canvasW : 1.0f;
    const float sy = (layout_.canvasH > 0.0f) ? static_cast<float>(viewH) / layout_.canvasH : 1.0f;
    const int px0 = static_cast<int>(std::floor(pr.getX() * sx * dpiScale));
    const int py0 = static_cast<int>(std::floor(pr.getY() * sy * dpiScale));
    const int px1 = static_cast<int>(std::ceil(pr.getRight() * sx * dpiScale));
    const int py1 = static_cast<int>(std::ceil(pr.getBottom() * sy * dpiScale));
    const int pw = juce::jmax(1, px1 - px0);
    const int ph = juce::jmax(1, py1 - py0);
    if (staticCache_.isValid() && staticCache_.getWidth() == pw && staticCache_.getHeight() == ph
        && std::abs(cachedDpiScale_ - dpiScale) <= 0.005f && cachedViewW_ == viewW
        && cachedViewH_ == viewH && cachedPhysX_ == px0 && cachedPhysY_ == py0)
        return;
    staticCache_ = juce::Image(juce::Image::RGB, pw, ph, false);
    {
        juce::Graphics gc(staticCache_);
        gc.setColour(layout_.obsidian);
        gc.fillAll();
        gc.addTransform(juce::AffineTransform::translation(
            static_cast<float>(-px0), static_cast<float>(-py0)));
        gc.addTransform(juce::AffineTransform::scale(sx * dpiScale, sy * dpiScale));
        drawStatic(gc);
    }
    cachedDpiScale_ = dpiScale;
    cachedPhysX_ = px0;
    cachedPhysY_ = py0;
    cachedViewW_ = viewW;
    cachedViewH_ = viewH;
}

void ChromaAstrolabe::drawStatic(juce::Graphics& g) const
{
    const auto pr = layout_.advanced.rightPanelRect.toFloat();
    const auto ca = layout_.advanced;
    g.setColour(juce::Colour(0xFF12100E));
    g.fillRoundedRectangle(pr, 7.0f);
    g.setColour(juce::Colour(0xFF1C1814));
    g.fillRoundedRectangle(pr.reduced(2.0f), 6.0f);
    // warm parchment vignette
    {
        juce::ColourGradient vg(juce::Colour(0x2EE9B872), pr.getCentreX(), pr.getCentreY(),
                                juce::Colour(0x00151311), pr.getRight(), pr.getBottom(), true);
        g.setGradientFill(vg);
        g.fillRoundedRectangle(pr.reduced(3.0f), 5.0f);
    }
    g.setColour(layout_.brass.withAlpha(0.75f));
    g.drawRoundedRectangle(pr.reduced(0.8f), 7.0f, 1.4f);
    g.setColour(layout_.brassDark.withAlpha(0.55f));
    g.drawRoundedRectangle(pr.reduced(5.0f), 5.0f, 0.8f);

    const auto tr = ca.astroTitleRect.toFloat();
    g.setColour(layout_.brass);
    g.setFont(VesperaLookAndFeel::displayFont(15.5f));
    g.drawFittedText("CHROMA ASTROLABE", tr.toNearestInt(), juce::Justification::centred, 1, 0.8f);

    const auto c = ca.astroCenter;
    const float R = ca.astroCompassRadius;
    const float hub = ca.astroHubRadius;
    // engraved rings
    g.setColour(layout_.brass.withAlpha(0.78f));
    g.drawEllipse(c.x - R, c.y - R, R * 2.0f, R * 2.0f, 1.6f);
    g.setColour(layout_.brassDark.withAlpha(0.80f));
    g.drawEllipse(c.x - R * 0.72f, c.y - R * 0.72f, R * 1.44f, R * 1.44f, 1.0f);
    g.drawEllipse(c.x - R * 1.08f, c.y - R * 1.08f, R * 2.16f, R * 2.16f, 0.8f);
    for (int i = 0; i < 72; ++i)
    {
        const float a = (-90.0f + static_cast<float>(i) * 5.0f) * kPi / 180.0f;
        const bool major = (i % 6 == 0);
        const float r0 = R * (major ? 0.90f : 0.95f);
        const float r1 = R * 1.03f;
        g.setColour((major ? layout_.brass : layout_.brassDark).withAlpha(major ? 0.75f : 0.45f));
        g.drawLine(c.x + std::cos(a) * r0, c.y + std::sin(a) * r0,
                   c.x + std::cos(a) * r1, c.y + std::sin(a) * r1, major ? 1.2f : 0.7f);
    }
    // 12 note medallions + letters
    for (int i = 0; i < 12; ++i)
    {
        const float a = (-90.0f + static_cast<float>(i) * 30.0f) * kPi / 180.0f;
        const float nx = c.x + std::cos(a) * R;
        const float ny = c.y + std::sin(a) * R;
        g.setColour(juce::Colour(0xFF151210));
        g.fillEllipse(nx - 8.0f, ny - 8.0f, 16.0f, 16.0f);
        g.setColour(layout_.brass.withAlpha(0.82f));
        g.drawEllipse(nx - 8.0f, ny - 8.0f, 16.0f, 16.0f, 1.0f);
        g.setColour(layout_.ivory.withAlpha(0.9f));
        g.setFont(VesperaLookAndFeel::boldFont(8.0f));
        g.drawFittedText(noteNameAt(layout_, i),
                         juce::Rectangle<float>(nx - 9.0f, ny - 6.5f, 18.0f, 13.0f).toNearestInt(),
                         juce::Justification::centred, 1, 0.7f);
    }
    // hub disc
    g.setColour(juce::Colour(0xFF201A14));
    g.fillEllipse(c.x - hub, c.y - hub, hub * 2.0f, hub * 2.0f);
    g.setColour(layout_.brass.withAlpha(0.88f));
    g.drawEllipse(c.x - hub, c.y - hub, hub * 2.0f, hub * 2.0f, 1.5f);
    g.setColour(layout_.brassDark.withAlpha(0.55f));
    g.drawEllipse(c.x - hub + 4.0f, c.y - hub + 4.0f, (hub - 4.0f) * 2.0f, (hub - 4.0f) * 2.0f, 0.8f);

    // bottom caption boxes
    const auto kr = ca.astroKeyRect.toFloat();
    const auto er = ca.astroEntropyRect.toFloat();
    g.setColour(juce::Colour(0xFF14110E));
    g.fillRoundedRectangle(kr, 4.0f);
    g.fillRoundedRectangle(er, 4.0f);
    g.setColour(layout_.brassDark.withAlpha(0.6f));
    g.drawRoundedRectangle(kr, 4.0f, 0.9f);
    g.drawRoundedRectangle(er, 4.0f, 0.9f);
    const auto kl = ca.astroKeyLockRect.toFloat();
    const auto dm = ca.astroDamperRect.toFloat();
    g.setColour(juce::Colour(0xFF14110E));
    g.fillRoundedRectangle(kl, 4.0f);
    g.fillRoundedRectangle(dm, 4.0f);
    g.setColour(layout_.brassDark.withAlpha(0.6f));
    g.drawRoundedRectangle(kl, 4.0f, 0.9f);
    g.drawRoundedRectangle(dm, 4.0f, 0.9f);
}

void ChromaAstrolabe::paintLive(juce::Graphics& g) const
{
    const auto ca = layout_.advanced;
    const auto c = ca.astroCenter;
    const float R = ca.astroCompassRadius;
    const float hub = ca.astroHubRadius;
    const auto& tel = telemetry_;

    // Active chord lines between strong pitch classes on the inner chroma ring.
    const float nodeRing = R * 0.72f;
    int active[12];
    int nActive = 0;
    for (int i = 0; i < 12; ++i)
        if (tel.chroma[i] > 0.30f || tel.g_str[i] > 0.30f)
            active[nActive++] = i;
    for (int a = 0; a < nActive; ++a)
        for (int b = a + 1; b < nActive; ++b)
        {
            const int i = active[a], j = active[b];
            const float strength = juce::jmin(1.0f, 0.5f * (tel.chroma[i] + tel.chroma[j]));
            const float ai = (-90.0f + static_cast<float>(i) * 30.0f) * kPi / 180.0f;
            const float aj = (-90.0f + static_cast<float>(j) * 30.0f) * kPi / 180.0f;
            g.setColour(layout_.honey.withAlpha(0.16f + 0.30f * strength));
            g.drawLine(c.x + std::cos(ai) * nodeRing, c.y + std::sin(ai) * nodeRing,
                       c.x + std::cos(aj) * nodeRing, c.y + std::sin(aj) * nodeRing, 1.0f);
        }
    // Warm honey-gold nodes on the 12 notes.
    for (int i = 0; i < 12; ++i)
    {
        const float a = (-90.0f + static_cast<float>(i) * 30.0f) * kPi / 180.0f;
        const float nx = c.x + std::cos(a) * nodeRing;
        const float ny = c.y + std::sin(a) * nodeRing;
        const float strength = juce::jlimit(0.0f, 1.0f,
            juce::jmax(tel.chroma[i], tel.g_str[i]));
        if (strength > 0.03f)
        {
            const float gr = 13.0f + 8.0f * strength;
            juce::ColourGradient glow(layout_.honey.withAlpha(0.42f * strength), nx, ny,
                                      layout_.honey.withAlpha(0.0f), nx + gr, ny, true);
            g.setGradientFill(glow);
            g.fillEllipse(nx - gr, ny - gr, gr * 2.0f, gr * 2.0f);
            g.setColour(layout_.champagne.withAlpha(0.55f + 0.45f * strength));
            g.fillEllipse(nx - 2.0f - 2.5f * strength, ny - 2.0f - 2.5f * strength,
                          4.0f + 5.0f * strength, 4.0f + 5.0f * strength);
        }
        g.setColour(layout_.brass.withAlpha(0.55f));
        g.drawLine(c.x + std::cos(a) * (hub + 1.0f), c.y + std::sin(a) * (hub + 1.0f),
                   c.x + std::cos(a) * (nodeRing - 5.0f),
                   c.y + std::sin(a) * (nodeRing - 5.0f), 0.7f);
    }

    // Central key label.
    const bool valid = telemetryValid(tel);
    g.setColour(layout_.ivory);
    if (valid)
    {
        g.setFont(VesperaLookAndFeel::displayFont(17.0f));
        g.drawFittedText(noteNameAt(layout_, keyTonic(tel)),
                         juce::Rectangle<float>(c.x - hub, c.y - 16.0f, hub * 2.0f, 18.0f).toNearestInt(),
                         juce::Justification::centred, 1, 0.7f);
        g.setFont(VesperaLookAndFeel::boldFont(8.0f));
        g.setColour(layout_.honey);
        g.drawFittedText(keyIsMinor(tel) ? "MINOR" : "MAJOR",
                         juce::Rectangle<float>(c.x - hub, c.y + 2.0f, hub * 2.0f, 13.0f).toNearestInt(),
                         juce::Justification::centred, 1, 0.7f);
    }
    else
    {
        g.setFont(VesperaLookAndFeel::displayFont(17.0f));
        g.drawFittedText(juce::String::fromUTF8("\xE2\x80\x94"),
                         juce::Rectangle<float>(c.x - hub, c.y - 10.0f, hub * 2.0f, 20.0f).toNearestInt(),
                         juce::Justification::centred, 1, 0.7f);
    }

    // KEY / ENTROPY caption.
    const auto kr = ca.astroKeyRect.toFloat();
    g.setFont(VesperaLookAndFeel::boldFont(9.5f));
    g.setColour(layout_.ivory);
    const juce::String keyLine = valid
        ? ("KEY  " + noteNameAt(layout_, keyTonic(tel)) + "  " + (keyIsMinor(tel) ? "MINOR" : "MAJOR"))
        : juce::String("KEY  ") + juce::String::fromUTF8("\xE2\x80\x94");
    g.drawFittedText(keyLine, kr.toNearestInt(), juce::Justification::centred, 1, 0.75f);

    const auto er = ca.astroEntropyRect.toFloat();
    g.setColour(layout_.honey);
    g.drawFittedText("ENTROPY   H " + juce::String(juce::jlimit(0.0f, 1.0f, tel.entropy), 2),
                     er.toNearestInt(), juce::Justification::centred, 1, 0.75f);

    // KEY LOCK horizontal brass indicator (w_key).
    const auto kl = ca.astroKeyLockRect.toFloat();
    g.setFont(VesperaLookAndFeel::boldFont(8.0f));
    g.setColour(layout_.ivory);
    g.drawFittedText("KEY LOCK", juce::Rectangle<float>(kl.getX() + 3.0f, kl.getY(),
                                                      56.0f, kl.getHeight()).toNearestInt(),
                     juce::Justification::centredLeft, 1, 0.7f);
    const juce::Rectangle<float> bar(kl.getX() + 60.0f, kl.getCentreY() - 3.0f,
                                     kl.getWidth() - 66.0f, 6.0f);
    g.setColour(juce::Colour(0xFF2A241C));
    g.fillRoundedRectangle(bar, 3.0f);
    const float wk = juce::jlimit(0.0f, 1.0f, tel.w_key);
    if (wk > 0.005f)
    {
        g.setColour(layout_.honey);
        g.fillRoundedRectangle(bar.withWidth(juce::jmax(3.0f, bar.getWidth() * wk)), 3.0f);
    }
    g.setColour(layout_.brassDark.withAlpha(0.8f));
    g.drawRoundedRectangle(bar.reduced(0.4f), 3.0f, 0.8f);

    // DAMPER honey lens (damper_gate).
    const auto dm = ca.astroDamperRect.toFloat();
    g.setFont(VesperaLookAndFeel::boldFont(8.0f));
    g.setColour(layout_.ivory);
    g.drawFittedText("DAMPER", juce::Rectangle<float>(dm.getX() + 3.0f, dm.getY(),
                                                    60.0f, dm.getHeight()).toNearestInt(),
                     juce::Justification::centredLeft, 1, 0.7f);
    const float dg = juce::jlimit(0.0f, 1.0f, tel.damper_gate);
    const float lx = dm.getX() + 84.0f;
    const float ly = dm.getCentreY();
    g.setColour(juce::Colour(0xFF2A241C));
    g.fillEllipse(lx - 7.0f, ly - 7.0f, 14.0f, 14.0f);
    if (dg > 0.01f)
    {
        juce::ColourGradient lens(layout_.honey.withAlpha(0.35f + 0.55f * dg), lx, ly,
                                  juce::Colour(0xFFE9B872).withAlpha(0.10f), lx + 12.0f, ly, true);
        g.setGradientFill(lens);
        g.fillEllipse(lx - 7.0f, ly - 7.0f, 14.0f, 14.0f);
        g.setColour(layout_.champagne.withAlpha(0.75f * dg));
        g.fillEllipse(lx - 3.0f, ly - 4.0f, 4.0f, 3.0f);
    }
    g.setColour(layout_.brass.withAlpha(0.8f));
    g.drawEllipse(lx - 7.0f, ly - 7.0f, 14.0f, 14.0f, 1.0f);
}

void ChromaAstrolabe::paint(juce::Graphics& g)
{
    const auto clipCanvas = clipCanvasFromGraphics(g, *this, layout_);
    const auto panel = layout_.advanced.rightPanelRect.toFloat();
    if (! panel.expanded(4.0f).intersects(clipCanvas))
        return;
    const float dpiScale = graphicsDpiScale(g);
    ensureStaticCache(g, dpiScale);
    blitPhysicalImage(g, staticCache_, cachedPhysX_, cachedPhysY_, dpiScale);

    const juce::Graphics::ScopedSaveState save(g);
    beginScaled(g, *this, layout_);
    paintLive(g);
}

bool ChromaAstrolabe::updateAndRepaint(bool idleMode)
{
    if (idleMode)
        return false;
    if (overrideEnabled_)
        telemetry_ = overrideTelemetry_;
    else
        processor_.copyHarmonyTelemetry(telemetry_);
    if (hasProcessed_ && !telemetryDiffers(telemetry_, processed_))
        return false;
    processed_ = telemetry_;
    hasProcessed_ = true;
    const auto px = panelPxRect();
    lastDirty_.clear();
    lastDirty_.add(px);
    repaint(px);
    return true;
}

void ChromaAstrolabe::setTelemetryOverrideForTest(const HarmonyTelemetry& tel, bool enabled)
{
    overrideTelemetry_ = tel;
    overrideEnabled_ = enabled;
    hasProcessed_ = false;
    if (enabled)
        updateAndRepaint(false);
}

void ChromaAstrolabe::resetTelemetryForTest()
{
    overrideEnabled_ = false;
    hasProcessed_ = false;
    telemetry_ = HarmonyTelemetry{};
    processed_ = HarmonyTelemetry{};
}

// ---------------------------------------------------------------------------
// MidiCcMapPanel
// ---------------------------------------------------------------------------
MidiCcMapPanel::MidiCcMapPanel(const UiLayout& layout, VesperaAudioProcessor& processor)
    : layout_(layout), processor_(processor)
{
    setInterceptsMouseClicks(true, false);
}

juce::Point<float> MidiCcMapPanel::toBase(juce::Point<float> p) const noexcept
{
    const float sx = scaleX(*this, layout_), sy = scaleY(*this, layout_);
    return { sx > 0.0f ? p.x / sx : p.x, sy > 0.0f ? p.y / sy : p.y };
}

int MidiCcMapPanel::collectRows(Row* rows, int maxRows) const noexcept
{
    const auto& router = processor_.midiRouter();
    int n = 0;
    for (int cc = 0; cc < 128 && n < maxRows; ++cc)
    {
        const int p = router.paramForCc(cc);
        if (p >= 0)
        {
            rows[n].cc = cc;
            rows[n].param = p;
            ++n;
        }
    }
    return n;
}

int MidiCcMapPanel::visibleRowsForTest() const
{
    Row rows[8];
    return collectRows(rows, 8);
}

bool MidiCcMapPanel::hitTest(int x, int y)
{
    if (! isVisible())
        return false;
    const auto panel = layout_.advanced.rightPanelRect.toFloat();
    return panel.contains(toBase({ static_cast<float>(x), static_cast<float>(y) }));
}

void MidiCcMapPanel::repaintPanel()
{
    const auto pr = layout_.advanced.rightPanelRect.toFloat();
    const float sx = scaleX(*this, layout_), sy = scaleY(*this, layout_);
    const auto px = juce::Rectangle<float>(pr.getX() * sx, pr.getY() * sy,
                                           pr.getWidth() * sx, pr.getHeight() * sy)
        .getSmallestIntegerContainer().expanded(2).getIntersection(getLocalBounds());
    lastDirty_.clear();
    lastDirty_.add(px);
    repaint(px);
}

bool MidiCcMapPanel::refreshFromRouter()
{
    return refreshFromRouter(false);
}

bool MidiCcMapPanel::refreshFromRouter(bool forceRepaint)
{
    const auto& router = processor_.midiRouter();
    uint64_t sig = 1469598103934665603ull;
    for (int cc = 0; cc < 128; ++cc)
    {
        const int p = router.paramForCc(cc);
        if (p >= 0)
        {
            sig = (sig ^ static_cast<uint64_t>(cc * 257 + p)) * 1099511628211ull;
        }
    }
    sig = (sig ^ static_cast<uint64_t>(router.learnTarget() + 2)) * 1099511628211ull;
    if (! forceRepaint && sig == lastSignature_)
        return false;
    lastSignature_ = sig;
    repaintPanel();
    return true;
}

void MidiCcMapPanel::paint(juce::Graphics& g)
{
    const auto clipCanvas = clipCanvasFromGraphics(g, *this, layout_);
    const auto pr = layout_.advanced.rightPanelRect.toFloat();
    if (! pr.expanded(4.0f).intersects(clipCanvas))
        return;
    const auto& ca = layout_.advanced;
    const juce::Graphics::ScopedSaveState save(g);
    beginScaled(g, *this, layout_);

    g.setColour(juce::Colour(0xFF12100E));
    g.fillRoundedRectangle(pr, 7.0f);
    g.setColour(juce::Colour(0xFF1B1713));
    g.fillRoundedRectangle(pr.reduced(2.0f), 6.0f);
    g.setColour(layout_.brass.withAlpha(0.75f));
    g.drawRoundedRectangle(pr.reduced(0.8f), 7.0f, 1.4f);
    g.setColour(layout_.brassDark.withAlpha(0.55f));
    g.drawRoundedRectangle(pr.reduced(5.0f), 5.0f, 0.8f);

    g.setColour(layout_.brass);
    g.setFont(VesperaLookAndFeel::displayFont(15.0f));
    g.drawFittedText("MIDI CC LEARN MAP", ca.midiTitleRect.toFloat().toNearestInt(),
                     juce::Justification::centred, 1, 0.8f);

    const auto table = ca.midiTableRect.toFloat();
    const char* headers[4] = { "CC", "PAR", "LEARN", "VALUE" };
    g.setFont(VesperaLookAndFeel::boldFont(8.0f));
    g.setColour(layout_.honey);
    for (int i = 0; i < 4; ++i)
    {
        const float x = ca.midiColumnX[i];
        const float w = i == 3 ? (table.getRight() - x) : (ca.midiColumnX[i + 1] - x - 2.0f);
        g.drawFittedText(headers[i], juce::Rectangle<float>(x, table.getY(), w, 16.0f).toNearestInt(),
                         juce::Justification::centredLeft, 1, 0.7f);
    }
    g.setColour(layout_.brassDark.withAlpha(0.55f));
    g.drawLine(table.getX(), table.getY() + 16.0f, table.getRight(), table.getY() + 16.0f, 0.8f);

    Row rows[8];
    const int nRows = collectRows(rows, juce::jmin(8, ca.midiVisibleRows));
    const float rowH = ca.midiRowHeight;
    const float rowsTop = table.getY() + 19.0f;
    const int learnTarget = processor_.midiRouter().learnTarget();
    g.setFont(VesperaLookAndFeel::uiFont(9.0f));
    for (int r = 0; r < nRows; ++r)
    {
        const float y = rowsTop + static_cast<float>(r) * rowH;
        const juce::Rectangle<float> rowRect(table.getX() - 2.0f, y - 1.0f,
                                             table.getWidth() + 4.0f, rowH);
        const bool selected = rows[r].cc == selectedCc_;
        if (selected)
        {
            g.setColour(layout_.honey.withAlpha(0.13f));
            g.fillRoundedRectangle(rowRect, 3.0f);
        }
        const int pIdx = juce::jlimit(0, static_cast<int>(kParamCount) - 1, rows[r].param);
        const auto& spec = kParamSpecs[static_cast<std::size_t>(pIdx)];
        g.setColour(layout_.ivory);
        g.drawText("CC " + juce::String(rows[r].cc),
                   juce::Rectangle<float>(ca.midiColumnX[0], y, 44.0f, rowH - 2.0f).toNearestInt(),
                   juce::Justification::centredLeft, false);
        g.drawFittedText(spec.displayName,
                         juce::Rectangle<float>(ca.midiColumnX[1], y,
                            ca.midiColumnX[2] - ca.midiColumnX[1] - 3.0f, rowH - 2.0f).toNearestInt(),
                         juce::Justification::centredLeft, 1, 0.72f);
        const bool learning = learnTarget == rows[r].param;
        g.setColour(learning ? layout_.honey : layout_.brass.withAlpha(0.75f));
        g.drawText(learning ? "ARMED" : "MAP",
                   juce::Rectangle<float>(ca.midiColumnX[2], y,
                       ca.midiColumnX[3] - ca.midiColumnX[2] - 2.0f, rowH - 2.0f).toNearestInt(),
                   juce::Justification::centredLeft, false);
        const auto* raw = processor_.parameters().getRawParameterValue(spec.id);
        const float rawVal = raw != nullptr ? raw->load() : spec.defaultValue;
        g.setColour(layout_.ivory.withAlpha(0.85f));
        g.drawFittedText(formatParamValue(spec, rawVal),
                         juce::Rectangle<float>(ca.midiColumnX[3], y,
                            juce::jmax(24.0f, table.getRight() - ca.midiColumnX[3]), rowH - 2.0f).toNearestInt(),
                         juce::Justification::centredLeft, 1, 0.6f);
    }
    if (nRows == 0)
    {
        g.setColour(layout_.ivory.withAlpha(0.55f));
        g.setFont(VesperaLookAndFeel::uiFont(9.5f));
        g.drawFittedText("No MIDI CC mappings",
                         juce::Rectangle<float>(table.getX(), rowsTop, table.getWidth(), 30.0f).toNearestInt(),
                         juce::Justification::centred, 1, 0.8f);
    }

    auto drawButton = [&](const UiRect& rr, const juce::String& label, bool enabled)
    {
        const auto r = rr.toFloat();
        g.setColour(enabled ? juce::Colour(0xFF2A241C) : juce::Colour(0xFF1A1714));
        g.fillRoundedRectangle(r, 5.0f);
        g.setColour((enabled ? layout_.brass : layout_.brassDark).withAlpha(0.8f));
        g.drawRoundedRectangle(r.reduced(0.6f), 5.0f, 1.1f);
        g.setColour(enabled ? layout_.ivory : layout_.ivory.withAlpha(0.4f));
        g.setFont(VesperaLookAndFeel::boldFont(9.5f));
        g.drawFittedText(label, r.toNearestInt(), juce::Justification::centred, 1, 0.75f);
    };
    drawButton(ca.midiClearSelectedRect, "Clear Selected", selectedCc_ >= 0 && nRows > 0);
    drawButton(ca.midiClearAllRect, "Clear All", processor_.midiRouter().mappingCount() > 0);

    const auto hint = ca.midiHintRect.toFloat();
    const int learnT = processor_.midiRouter().learnTarget();
    if (learnT >= 0 && learnT < static_cast<int>(kParamCount))
    {
        g.setColour(layout_.honey);
        g.setFont(VesperaLookAndFeel::boldFont(8.5f));
        g.drawFittedText("LEARN: " + juce::String(kParamSpecs[static_cast<std::size_t>(learnT)].displayName)
                             + " - move a CC controller",
                         hint.toNearestInt(), juce::Justification::centred, 1, 0.72f);
    }
    else
    {
        g.setColour(layout_.ivory.withAlpha(0.65f));
        g.setFont(VesperaLookAndFeel::uiFont(8.5f));
        g.drawFittedText("Right-click any knob: MIDI Learn (CC)",
                         hint.toNearestInt(), juce::Justification::centred, 1, 0.72f);
    }
}

void MidiCcMapPanel::mouseDown(const juce::MouseEvent& e)
{
    if (e.mods.isPopupMenu())
        return;
    const auto p = toBase(e.position);
    const auto& ca = layout_.advanced;
    if (ca.midiClearAllRect.contains(p.x, p.y))
    {
        processor_.midiRouter().clearAllMappings();
        selectedCc_ = -1;
        refreshFromRouter(true);
        return;
    }
    if (ca.midiClearSelectedRect.contains(p.x, p.y))
    {
        if (selectedCc_ >= 0)
        {
            const int paramIdx = processor_.midiRouter().paramForCc(selectedCc_);
            if (paramIdx >= 0)
                processor_.midiRouter().clearMappingForParam(paramIdx);
            selectedCc_ = -1;
            refreshFromRouter(true);
        }
        return;
    }
    Row rows[8];
    const int nRows = collectRows(rows, juce::jmin(8, ca.midiVisibleRows));
    const float rowsTop = ca.midiTableRect.y + 19.0f;
    if (p.y >= rowsTop && p.x >= ca.midiTableRect.x
        && p.x <= ca.midiTableRect.x + ca.midiTableRect.w)
    {
        const int idx = static_cast<int>((p.y - rowsTop) / juce::jmax(1.0f, ca.midiRowHeight));
        if (idx >= 0 && idx < nRows)
        {
            selectedCc_ = rows[idx].cc;
            repaintPanel();
        }
    }
}

// ---------------------------------------------------------------------------
// SpotlightOverlay
// ---------------------------------------------------------------------------
SpotlightOverlay::SpotlightOverlay(const UiLayout& layout) : layout_(layout)
{
    setInterceptsMouseClicks(false, false);
    setOpaque(false);
}

void SpotlightOverlay::setState(float progress, const juce::StringArray& targets, bool visible)
{
    progress = juce::jlimit(0.0f, 1.0f, progress);
    if (std::abs(progress - progress_) < 0.0005f && targets == targets_ && visible == stateVisible_)
        return;
    progress_ = progress;
    targets_ = targets;
    stateVisible_ = visible;
    const float sy = layout_.canvasH > 0.0f ? static_cast<float>(getHeight()) / layout_.canvasH : 1.0f;
    const auto px = juce::Rectangle<int>(0, 0, getWidth(),
        juce::jmin(getHeight(), static_cast<int>(std::ceil((layout_.advanced.topY + 4.0f) * sy))))
        .expanded(2).getIntersection(getLocalBounds());
    lastDirty_.clear();
    lastDirty_.add(px);
    repaint(px);
}

void SpotlightOverlay::paint(juce::Graphics& g)
{
    if (! stateVisible_ || progress_ <= 0.001f)
        return;
    const juce::Graphics::ScopedSaveState save(g);
    beginScaled(g, *this, layout_);
    const float topY = layout_.advanced.topY;
    // Feathered dark veil on the upper console (clicks still pass through).
    {
        juce::ColourGradient veil(juce::Colours::black.withAlpha(0.30f * progress_), 0.0f, 0.0f,
                                  juce::Colours::black.withAlpha(0.24f * progress_), 0.0f, topY, false);
        g.setGradientFill(veil);
        g.fillRect(0.0f, 0.0f, layout_.canvasW, topY);
        juce::ColourGradient feather(juce::Colours::black.withAlpha(0.24f * progress_), 0.0f,
                                     topY - 48.0f, juce::Colours::black.withAlpha(0.42f * progress_),
                                     0.0f, topY, false);
        g.setGradientFill(feather);
        g.fillRect(0.0f, topY - 48.0f, layout_.canvasW, 48.0f);
    }
    // Highlight the pedal knobs relevant for the active tab.
    for (const auto& k : layout_.mainKnobs)
    {
        if (! targets_.contains(k.label, true))
            continue;
        const auto c = juce::Point<float>(k.center);
        const float gr = 62.0f;
        juce::ColourGradient glow(layout_.honey.withAlpha(0.36f * progress_), c.x, c.y,
                                  layout_.honey.withAlpha(0.0f), c.x + gr, c.y, true);
        g.setGradientFill(glow);
        g.fillEllipse(c.x - gr, c.y - gr, gr * 2.0f, gr * 2.0f);
        g.setColour(layout_.honey.withAlpha(0.88f * progress_));
        g.drawEllipse(c.x - 33.0f, c.y - 33.0f, 66.0f, 66.0f, 1.8f);
        g.setColour(layout_.brass.withAlpha(0.45f * progress_));
        g.drawEllipse(c.x - 37.0f, c.y - 37.0f, 74.0f, 74.0f, 0.8f);
    }
}

// ---------------------------------------------------------------------------
// AdvancedDrawer
// ---------------------------------------------------------------------------
AdvancedDrawer::AdvancedDrawer(const SpriteMipCache& cache, UiLayout& layout,
                               juce::AudioProcessorValueTreeState& apvts,
                               VesperaAudioProcessor& processor)
    : cache_(cache)
    , layout_(layout)
    , apvts_(apvts)
    , processor_(processor)
    , astrolabe_(layout, processor)
    , midiPanel_(layout, processor)
{
    setOpaque(false);
    setVisible(false);
    setInterceptsMouseClicks(true, true);
    const int count = juce::jmin(36, layout_.advanced.controlCount);
    for (int i = 0; i < count; ++i)
    {
        auto cell = std::make_unique<AdvancedControlCell>(
            cache_, layout_, layout_.advanced.controls[static_cast<std::size_t>(i)], apvts_,
            processor_);
        cell->onParamContextMenu = [this](int idx, juce::Component* target)
        {
            if (onParamContextMenu)
                onParamContextMenu(idx, target);
        };
        cell->onWake = [this]
        {
            if (onWake)
                onWake();
        };
        cell->setVisible(false);
        addAndMakeVisible(cell.get());
        cells_[static_cast<std::size_t>(i)] = std::move(cell);
    }
    addAndMakeVisible(astrolabe_);
    astrolabe_.setVisible(false);
    addAndMakeVisible(midiPanel_);
    midiPanel_.setVisible(false);
}

juce::Point<float> AdvancedDrawer::toBase(juce::Point<float> p) const noexcept
{
    const float sx = scaleX(*this, layout_), sy = scaleY(*this, layout_);
    return { sx > 0.0f ? p.x / sx : p.x, sy > 0.0f ? p.y / sy : p.y };
}

juce::Rectangle<int> AdvancedDrawer::canvasToPx(juce::Rectangle<float> r) const noexcept
{
    const float sx = scaleX(*this, layout_), sy = scaleY(*this, layout_);
    return juce::Rectangle<float>(r.getX() * sx, r.getY() * sy, r.getWidth() * sx,
                                  r.getHeight() * sy)
        .getSmallestIntegerContainer().expanded(1).getIntersection(getLocalBounds());
}

void AdvancedDrawer::resized()
{
    const auto b = getLocalBounds();
    for (auto& cell : cells_)
        if (cell != nullptr)
            cell->setBounds(b);
    astrolabe_.setBounds(b);
    midiPanel_.setBounds(b);
}

bool AdvancedDrawer::isTabActive(int tab) const noexcept
{
    return openTarget_ && !animating_ && progress_ >= 0.999f && activeTab_ == tab;
}

void AdvancedDrawer::updateChildVisibility()
{
    for (auto& cell : cells_)
        if (cell != nullptr)
            cell->setVisible(openTarget_ && !animating_ && progress_ >= 0.999f
                             && cell->control().tabIndex == activeTab_);
    astrolabe_.setVisible(isTabActive(3));
    midiPanel_.setVisible(isTabActive(4));
}

void AdvancedDrawer::notifySlideState()
{
    if (! onSlideState)
        return;
    const float eased = progress_ * progress_ * (3.0f - 2.0f * progress_);
    juce::StringArray targets;
    if (activeTab_ >= 0 && activeTab_ < 5)
        targets = layout_.advanced.tabs[static_cast<std::size_t>(activeTab_)].spotlightControls;
    onSlideState(eased, targets, openTarget_ || progress_ > 0.001f);
}

void AdvancedDrawer::setActiveTab(int tab)
{
    tab = juce::jlimit(0, 4, tab);
    if (tab == activeTab_)
        return;
    activeTab_ = tab;
    updateChildVisibility();
    refreshValues();
    if (tab == 3)
        astrolabe_.updateAndRepaint(false);
    if (tab == 4)
        midiPanel_.refreshFromRouter(true);
    notifySlideState();
    if (getHeight() > 0)
    {
        const float sy = scaleY(*this, layout_);
        const int y = static_cast<int>(std::floor(layout_.advanced.topY * sy));
        lastDirty_.clear();
        lastDirty_.add({ 0, y, getWidth(), getHeight() - y });
        repaint(0, y, getWidth(), getHeight() - y);
    }
}

void AdvancedDrawer::open(bool instant)
{
    if (openTarget_ && (instant || progress_ >= 0.999f) && !animating_)
        return;
    openTarget_ = true;
    setVisible(true);
    if (instant)
    {
        stopTimer();
        animating_ = false;
        progress_ = 1.0f;
        slideSnapshot_ = {};
        updateChildVisibility();
        refreshValues();
        if (activeTab_ == 3)
            astrolabe_.updateAndRepaint(false);
        if (activeTab_ == 4)
            midiPanel_.refreshFromRouter(true);
        notifySlideState();
        repaint();
        return;
    }
    slidingOpen_ = true;
    if (! animating_)
        progress_ = 0.0f;
    animating_ = true;
    slideSnapshot_ = {};
    lastTickMs_ = juce::Time::getMillisecondCounterHiRes();
    updateChildVisibility();
    notifySlideState();
    startTimerHz(60);
    repaint();
}

void AdvancedDrawer::close(bool instant)
{
    if (! openTarget_ && progress_ <= 0.001f && !animating_)
        return;
    openTarget_ = false;
    if (instant)
    {
        stopTimer();
        animating_ = false;
        progress_ = 0.0f;
        slideSnapshot_ = {};
        updateChildVisibility();
        setVisible(false);
        notifySlideState();
        return;
    }
    slidingOpen_ = false;
    animating_ = true;
    slideSnapshot_ = {};
    lastTickMs_ = juce::Time::getMillisecondCounterHiRes();
    updateChildVisibility();
    notifySlideState();
    startTimerHz(60);
    repaint();
}

void AdvancedDrawer::toggle(bool instant)
{
    if (openTarget_)
        close(instant);
    else
        open(instant);
}

void AdvancedDrawer::openInstantForTest(int tab)
{
    activeTab_ = juce::jlimit(0, 4, tab);
    stopTimer();
    animating_ = false;
    openTarget_ = true;
    progress_ = 1.0f;
    slideSnapshot_ = {};
    setVisible(true);
    updateChildVisibility();
    refreshValues();
    if (activeTab_ == 3)
        astrolabe_.updateAndRepaint(false);
    if (activeTab_ == 4)
        midiPanel_.refreshFromRouter(true);
    notifySlideState();
    repaint();
}

void AdvancedDrawer::closeInstantForTest()
{
    close(true);
}

void AdvancedDrawer::beginSlideOpenForTest()
{
    stopTimer();
    openTarget_ = true;
    animating_ = true;
    slidingOpen_ = true;
    progress_ = 0.0f;
    slideSnapshot_ = {};
    setVisible(true);
    updateChildVisibility();
    notifySlideState();
    repaint();
}

float AdvancedDrawer::advanceSlideForTest(float dtSeconds)
{
    advanceAnimation(dtSeconds);
    return progress_;
}

void AdvancedDrawer::advanceAnimation(float dtSeconds)
{
    if (! animating_)
        return;
    const float duration = static_cast<float>(juce::jmax(1, layout_.advanced.slideMs)) / 1000.0f;
    const float step = dtSeconds / duration;
    if (slidingOpen_)
        progress_ = juce::jmin(1.0f, progress_ + step);
    else
        progress_ = juce::jmax(0.0f, progress_ - step);
    notifySlideState();
    const float sy = scaleY(*this, layout_);
    float eased = progress_ * progress_ * (3.0f - 2.0f * progress_);
    const float topView = (layout_.advanced.topY
                           + (1.0f - eased) * (layout_.canvasH - layout_.advanced.topY)) * sy;
    const int y0 = juce::jmax(0, static_cast<int>(std::floor(topView)) - 2);
    if (getHeight() > 0)
    {
        lastDirty_.clear();
        lastDirty_.add({ 0, y0, getWidth(), getHeight() - y0 });
        repaint(0, y0, getWidth(), getHeight() - y0);
    }
    const bool done = slidingOpen_ ? progress_ >= 0.9999f : progress_ <= 0.0001f;
    if (done)
    {
        stopTimer();
        animating_ = false;
        if (slidingOpen_)
        {
            progress_ = 1.0f;
            openTarget_ = true;
            updateChildVisibility();
            refreshValues();
            if (activeTab_ == 3)
                astrolabe_.updateAndRepaint(false);
            if (activeTab_ == 4)
                midiPanel_.refreshFromRouter(true);
        }
        else
        {
            progress_ = 0.0f;
            openTarget_ = false;
            slideSnapshot_ = {};
            updateChildVisibility();
            setVisible(false);
        }
        notifySlideState();
        repaint();
    }
}

void AdvancedDrawer::timerCallback()
{
    const double now = juce::Time::getMillisecondCounterHiRes();
    const float dt = static_cast<float>(juce::jlimit(0.001, 0.05, (now - lastTickMs_) / 1000.0));
    lastTickMs_ = now;
    advanceAnimation(dt);
}

float AdvancedDrawer::currentTopLogicalView() const noexcept
{
    const float sy = scaleY(*this, layout_);
    const float eased = progress_ * progress_ * (3.0f - 2.0f * progress_);
    return (layout_.advanced.topY
            + (1.0f - eased) * (layout_.canvasH - layout_.advanced.topY)) * sy;
}

void AdvancedDrawer::buildSlideSnapshot(float dpiScale)
{
    const int viewW = juce::jmax(1, getWidth());
    const int viewH = juce::jmax(1, getHeight());
    const float sx = layout_.canvasW > 0.0f
                         ? static_cast<float>(viewW) / layout_.canvasW : 1.0f;
    const float sy = layout_.canvasH > 0.0f
                         ? static_cast<float>(viewH) / layout_.canvasH : 1.0f;
    const int physW = juce::jmax(1, juce::roundToInt(static_cast<float>(viewW) * dpiScale));
    const int physH = juce::jmax(1, juce::roundToInt(
        (layout_.canvasH - layout_.advanced.topY) * sy * dpiScale));
    slideSnapshot_ = juce::Image(juce::Image::RGB, physW, physH, false);
    {
        juce::Graphics gc(slideSnapshot_);
        gc.addTransform(juce::AffineTransform::scale(dpiScale));
        gc.addTransform(juce::AffineTransform::translation(
            0.0f, -layout_.advanced.topY * sy));
        paintChrome(gc);
        for (auto& cell : cells_)
            if (cell != nullptr && cell->control().tabIndex == activeTab_)
                cell->paint(gc);
        if (activeTab_ == 3)
            astrolabe_.paint(gc);
        else if (activeTab_ == 4)
            midiPanel_.paint(gc);
    }
    snapshotDpiScale_ = dpiScale;
    snapshotPhysW_ = physW;
    snapshotPhysH_ = physH;
    ++snapshotBuilds_;
}

void AdvancedDrawer::paintChrome(juce::Graphics& g)
{
    const juce::Graphics::ScopedSaveState save(g);
    beginScaled(g, *this, layout_);
    const auto& ca = layout_.advanced;
    const float topY = ca.topY;
    // Drawer body: matte obsidian with a subtle vertical graphite sheen.
    {
        juce::ColourGradient body(juce::Colour(0xFF1A1714), 0.0f, topY,
                                  juce::Colour(0xFF100F0D), 0.0f, layout_.canvasH, false);
        g.setGradientFill(body);
        g.fillRect(0.0f, topY, layout_.canvasW, layout_.canvasH - topY);
    }
    // Top brass hairline + tab band.
    g.setColour(layout_.brass.withAlpha(0.80f));
    g.fillRect(0.0f, topY, layout_.canvasW, 1.2f);
    g.setColour(juce::Colour(0xFF14110E));
    g.fillRect(0.0f, topY + 2.0f, layout_.canvasW, 37.0f);
    g.setColour(layout_.brassDark.withAlpha(0.62f));
    g.fillRect(ca.contentRect.x, ca.separatorY, ca.contentRect.w, 1.0f);

    for (const auto& t : ca.tabs)
    {
        const bool active = t.index == activeTab_;
        if (active)
        {
            g.setColour(layout_.honey.withAlpha(0.10f));
            g.fillRect(t.rect.toFloat());
        }
        g.setColour(active ? layout_.honey : layout_.ivory.withAlpha(0.62f));
        g.setFont(active ? VesperaLookAndFeel::boldFont(10.0f)
                         : VesperaLookAndFeel::uiFont(10.0f));
        g.drawFittedText(t.title, t.labelRect.toFloat().toNearestInt(),
                         juce::Justification::centred, 1, 0.68f);
        if (active)
        {
            g.setColour(layout_.honey);
            g.fillRect(t.rect.x + 10.0f, t.rect.y + t.rect.h - 3.0f,
                       t.rect.w - 20.0f, 2.2f);
        }
        if (t.index > 0)
        {
            g.setColour(layout_.brassDark.withAlpha(0.35f));
            g.fillRect(t.rect.x - 1.0f, t.rect.y + 7.0f, 1.0f, t.rect.h - 14.0f);
        }
    }

    // Bottom close tongue "ADVANCED DOWN" (same hit zone as the console tongue).
    const auto hb = layout_.advancedBBox.toFloat();
    juce::Path tongue;
    tongue.startNewSubPath(hb.getX() + 10.0f, hb.getY());
    tongue.lineTo(hb.getRight() - 10.0f, hb.getY());
    tongue.lineTo(hb.getRight(), hb.getBottom());
    tongue.lineTo(hb.getX(), hb.getBottom());
    tongue.closeSubPath();
    g.setColour(juce::Colour(0xFF1C1814));
    g.fillPath(tongue);
    g.setColour(layout_.brass.withAlpha(0.80f));
    g.strokePath(tongue, juce::PathStrokeType(1.1f));
    g.setColour(layout_.ivory);
    g.setFont(VesperaLookAndFeel::boldFont(9.5f));
    g.drawFittedText(juce::String::fromUTF8("ADVANCED \xE2\x96\xBC"),
                     hb.reduced(8.0f, 2.0f).toNearestInt(),
                     juce::Justification::centred, 1, 0.75f);
}

void AdvancedDrawer::paint(juce::Graphics& g)
{
    if (animating_)
    {
        const float dpiScale = graphicsDpiScale(g);
        const int viewW = juce::jmax(1, getWidth());
        const int viewH = juce::jmax(1, getHeight());
        const int physW = juce::jmax(1, juce::roundToInt(static_cast<float>(viewW) * dpiScale));
        if (! slideSnapshot_.isValid() || std::abs(snapshotDpiScale_ - dpiScale) > 0.005f
            || snapshotPhysW_ != physW || snapshotPhysH_ != juce::jmax(1, juce::roundToInt(
                (layout_.canvasH - layout_.advanced.topY)
                * (static_cast<float>(viewH) / juce::jmax(1.0f, layout_.canvasH)) * dpiScale)))
            buildSlideSnapshot(dpiScale);
        const int physY = juce::roundToInt(currentTopLogicalView() * dpiScale);
        blitPhysicalImage(g, slideSnapshot_, 0, physY, dpiScale);
        return;
    }
    if (! openTarget_ || progress_ < 0.999f)
        return;
    paintChrome(g);
}

bool AdvancedDrawer::hitTest(int x, int y)
{
    if (! isVisible())
        return false;
    const float topView = currentTopLogicalView();
    return static_cast<float>(y) >= topView - 1.0f;
}

void AdvancedDrawer::mouseDown(const juce::MouseEvent& e)
{
    if (animating_)
        return;
    if (onWake)
        onWake();
    const auto p = toBase(e.position);
    if (layout_.advancedBBox.contains(p.x, p.y))
    {
        close();
        return;
    }
    for (const auto& t : layout_.advanced.tabs)
    {
        if (t.rect.contains(p.x, p.y))
        {
            setActiveTab(t.index);
            return;
        }
    }
}

void AdvancedDrawer::refreshValues()
{
    for (auto& cell : cells_)
        if (cell != nullptr && cell->isVisible())
            cell->refreshValue();
}

void AdvancedDrawer::refreshMidiPanel()
{
    if (midiPanel_.isVisible())
        midiPanel_.refreshFromRouter();
}

bool AdvancedDrawer::tickTelemetry(bool idleMode)
{
    if (idleMode || !openTarget_ || animating_ || progress_ < 0.999f || activeTab_ != 3)
        return false;
    return astrolabe_.updateAndRepaint(false);
}

bool AdvancedDrawer::tickMidiPanel(bool idleMode)
{
    if (idleMode || !openTarget_ || animating_ || progress_ < 0.999f || activeTab_ != 4)
        return false;
    return midiPanel_.refreshFromRouter();
}

bool AdvancedDrawer::isDragging() const noexcept
{
    for (const auto& cell : cells_)
        if (cell != nullptr && cell->isDragging())
            return true;
    return false;
}

void AdvancedDrawer::prepareIdleAuditForTest()
{
    openInstantForTest(3);
    astrolabe_.resetTelemetryForTest();
}
} // namespace vespera
