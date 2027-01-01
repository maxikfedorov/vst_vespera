#include "advanced_drawer.h"

#include "plugin_processor.h"
#include "vespera_look_and_feel.h"

#include <algorithm>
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

const juce::Colour kLabelIvory (0xFFE6DAC6);
const juce::Colour kValueChampagne (0xFFD8CBB4);
const juce::Colour kChoiceActive (0xFFE8C170);
const juce::Colour kChoiceIdle (0xFF968A79);
const juce::Colour kTitleBrass (0xFFDEC38B);
const juce::Colour kTelemetryMuted (0xFF9B8E7B);
const juce::Colour kTabIdle (0xFF9E9280);
const juce::Colour kTabActive (0xFFF4E9D2);
const juce::Colour kTongueText (0xFFD8C9AE);
const juce::Colour kTickLitCore (0xFFFCE7B8);
const juce::Colour kTickLitWarm (0xFFF4D28A);
const juce::Colour kTickBloom (0xFFE9B872);
const juce::Colour kTickUnlit (0xFF6B5638);
constexpr float kChevronFadeSeconds = 0.16f;
const juce::Colour kDrawerTop (0xFF1C1815);
const juce::Colour kDrawerBottom (0xFF13100E);
constexpr float kChoiceRowHeight = 23.0f;
constexpr float kChoiceFontSize = 13.2f;
constexpr float kChoiceGap = 10.0f;
constexpr float kChoiceGrooveWidth = 12.0f;
constexpr float kChoiceBeadDiameter = 9.5f;
constexpr float kArcInner = 29.0f;
constexpr float kArcOuter = 33.0f;
constexpr float kCollapseHitX = 380.0f;
constexpr float kCollapseHitY = 684.0f;
constexpr float kCollapseHitW = 200.0f;
constexpr float kCollapseHitH = 36.0f;
constexpr float kChevronCenterX = 480.0f;
constexpr float kChevronCenterY = 702.0f;
constexpr float kChevronHalfW = 7.0f;
constexpr float kChevronHalfH = 3.0f;
constexpr float kChevronWingHalfLen = 125.0f;
constexpr float kChevronGlowDirtyX = 320.0f;
constexpr float kChevronGlowDirtyY = 678.0f;
constexpr float kChevronGlowDirtyW = 320.0f;
constexpr float kChevronGlowDirtyH = 42.0f;

std::array<juce::Point<float>, 3> arrowTriangle(float ax, float ay, bool left) noexcept
{
    if (left)
        return { juce::Point<float>(ax - 3.8f, ay),
                 juce::Point<float>(ax + 3.8f, ay - 5.6f),
                 juce::Point<float>(ax + 3.8f, ay + 5.6f) };
    return { juce::Point<float>(ax + 3.8f, ay),
             juce::Point<float>(ax - 3.8f, ay - 5.6f),
             juce::Point<float>(ax - 3.8f, ay + 5.6f) };
}

void drawTrackedText(juce::Graphics& g, const juce::String& text,
                     juce::Rectangle<float> area, const juce::Font& font,
                     juce::Colour colour, float tracking, float fit = 0.78f)
{
    g.setColour(colour);
    g.setFont(font.withExtraKerningFactor(tracking));
    g.drawFittedText(text, area.toNearestInt(), juce::Justification::centred, 1, fit);
}

juce::String paramNameById(const char* id)
{
    const int idx = findParamIndex(id);
    return idx >= 0 ? juce::String(kParamSpecs[static_cast<std::size_t>(idx)].displayName)
                    : juce::String(id);
}

void drawRecessedPanel(juce::Graphics& g, const juce::Rectangle<float>& pr)
{
    juce::ColourGradient fill(juce::Colour(0xFF201B16), pr.getX(), pr.getY(),
                              juce::Colour(0xFF12100D), pr.getX(), pr.getBottom(), false);
    g.setGradientFill(fill);
    g.fillRoundedRectangle(pr, 7.0f);
    g.setColour(juce::Colour(0xFF8C6A3F).withAlpha(0.55f));
    g.drawRoundedRectangle(pr.reduced(2.2f), 5.2f, 0.8f);
    g.setColour(juce::Colour(0xFFC2A878).withAlpha(0.78f));
    g.drawRoundedRectangle(pr.reduced(0.7f), 6.5f, 1.3f);
}

void drawPanelTitle(juce::Graphics& g, const juce::Rectangle<float>& pr,
                    const juce::String& title, const juce::Rectangle<float>& titleRect)
{
    juce::ignoreUnused(pr);
    // Titles sit strictly above the intact panel frame on clean drawer background;
    // no dark patch and no break in the continuous top brass hairline.
    drawTrackedText(g, title, titleRect, VesperaLookAndFeel::boldFont(12.5f),
                    kTitleBrass, 0.10f, 0.78f);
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

float AdvancedControlCell::choiceMaxLabelWidth() const
{
    const auto font = VesperaLookAndFeel::boldFont(kChoiceFontSize);
    float maxW = 1.0f;
    for (const auto& choice : control_.choices)
        maxW = juce::jmax(maxW, font.getStringWidthFloat(choice));
    return maxW;
}

juce::Rectangle<float> AdvancedControlCell::choiceTextRect(float rowHeight) const
{
    const int n = juce::jmax(1, control_.choices.size());
    const float totalH = rowHeight * static_cast<float>(n);
    const float maxW = choiceMaxLabelWidth();
    const float totalW = maxW + kChoiceGap + kChoiceGrooveWidth;
    const float blockLeft = control_.center.x - totalW * 0.5f;
    const float top = control_.center.y - totalH * 0.5f + 15.0f;
    return { blockLeft, top, maxW, totalH };
}

juce::Rectangle<float> AdvancedControlCell::choiceListRect(float rowHeight) const
{
    const auto text = choiceTextRect(rowHeight);
    return { text.getX(), text.getY(),
             text.getWidth() + kChoiceGap + kChoiceGrooveWidth, text.getHeight() };
}

juce::Rectangle<float> AdvancedControlCell::choiceGrooveRect(float rowHeight) const
{
    const auto text = choiceTextRect(rowHeight);
    return { text.getRight() + kChoiceGap, text.getY(), kChoiceGrooveWidth, text.getHeight() };
}

int AdvancedControlCell::choiceIndexAt(juce::Point<float> p, float rowHeight) const noexcept
{
    const int n = juce::jmax(1, control_.choices.size());
    const auto text = choiceTextRect(rowHeight);
    const auto groove = choiceGrooveRect(rowHeight);
    if (p.y < text.getY() || p.y >= text.getBottom())
        return -1;
    if (p.x < text.getX() - 4.0f || p.x > groove.getRight() + 5.0f)
        return -1;
    return juce::jlimit(0, n - 1, static_cast<int>(std::floor((p.y - text.getY()) / rowHeight)));
}

ChoiceGeometryAudit AdvancedControlCell::choiceGeometryForTest() const
{
    const auto text = choiceTextRect(kChoiceRowHeight);
    const auto groove = choiceGrooveRect(kChoiceRowHeight);
    ChoiceGeometryAudit a;
    a.centerX = control_.center.x;
    a.maxLabelW = text.getWidth();
    a.gap = kChoiceGap;
    a.grooveW = kChoiceGrooveWidth;
    a.totalW = groove.getRight() - text.getX();
    a.blockLeft = text.getX();
    a.centroidX = 0.5f * (text.getX() + groove.getRight());
    a.fontPx = kChoiceFontSize;
    a.rowHeight = kChoiceRowHeight;
    a.beadDiameter = kChoiceBeadDiameter;
    return a;
}

std::array<juce::Point<float>, 6> AdvancedControlCell::midiArrowVerticesForTest() const
{
    const auto c = control_.center;
    const float capLeft = c.x - 62.0f;
    const float capRight = c.x + 62.0f;
    const auto left = arrowTriangle(capLeft + 15.0f, c.y, true);
    const auto right = arrowTriangle(capRight - 15.0f, c.y, false);
    return { left[0], left[1], left[2], right[0], right[1], right[2] };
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
        {
            const auto list = choiceListRect(kChoiceRowHeight);
            const auto groove = choiceGrooveRect(kChoiceRowHeight);
            body = list.getUnion(groove).expanded(4.0f, 3.0f);
        }
    }
    else
    {
        body = body.getUnion(control_.valueRect.toFloat());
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

    drawTrackedText(g, control_.displayName.toUpperCase(), control_.labelRect.toFloat(),
                    VesperaLookAndFeel::boldFont(11.8f), kLabelIvory, 0.04f, 0.72f);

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
    const float angleDeg = -135.0f + 270.0f * norm;
    const float centreRad = (angleDeg - 90.0f) * kPi / 180.0f;

    // Soft circular contact shadow under the brass knob (gradient alpha, no layers).
    {
        const float sr = rKnob + 9.0f;
        juce::ColourGradient shadow(juce::Colours::black.withAlpha(0.58f), c.x, c.y + 4.0f,
                                    juce::Colours::black.withAlpha(0.0f), c.x, c.y + sr, true);
        g.setGradientFill(shadow);
        g.fillEllipse(c.x - sr, c.y - sr + 4.5f, sr * 2.0f, sr * 2.0f);
    }
    // Brass knob halo: 25% of 7C.2 level (applied centrally in drawSoftKnobHalo()).
    if (hover_ || dragging_)
        drawSoftKnobHalo(g, c, rKnob, dragging_ ? 0.38f : 0.30f, rKnob + 14.0f,
                         layout_.honey, layout_.champagne, true);

    // 27-tick scale: two-pass core + soft bloom for lit ticks; muted unlit ticks.
    for (int i = 0; i < 27; ++i)
    {
        const float frac = static_cast<float>(i) / 26.0f;
        const float valueDeg = -135.0f + 270.0f * frac;
        const float a = (valueDeg - 90.0f) * kPi / 180.0f;
        const bool cardinal = (i == 0 || i == 13 || i == 26);
        const bool major = (i % 3 == 0);
        const float inner = cardinal ? (kArcInner - 1.5f) : (major ? (kArcInner - 0.5f) : (kArcInner + 0.5f));
        const float outer = cardinal ? (kArcOuter + 1.5f) : (major ? (kArcOuter + 0.8f) : kArcOuter);
        const float x0 = c.x + std::cos(a) * inner;
        const float y0 = c.y + std::sin(a) * inner;
        const float x1 = c.x + std::cos(a) * outer;
        const float y1 = c.y + std::sin(a) * outer;
        const bool lit = frac <= norm + 0.02f;
        if (lit)
        {
            g.setColour(kTickBloom.withAlpha(cardinal ? 0.34f : (major ? 0.28f : 0.22f)));
            g.drawLine(x0, y0, x1, y1, cardinal ? 4.0f : (major ? 3.1f : 2.4f));
            g.setColour((cardinal ? kTickLitCore : kTickLitWarm)
                            .withAlpha(cardinal ? 1.0f : (major ? 0.95f : 0.88f)));
            g.drawLine(x0, y0, x1, y1, cardinal ? 2.0f : (major ? 1.5f : 1.1f));
        }
        else
        {
            g.setColour(kTickUnlit.withAlpha(cardinal ? 0.60f : (major ? 0.50f : 0.38f)));
            g.drawLine(x0, y0, x1, y1, cardinal ? 1.35f : (major ? 1.0f : 0.75f));
        }
    }
    {
        const float pin = kArcInner - 1.0f;
        const float pout = kArcOuter + 2.0f;
        const float px0 = c.x + std::cos(centreRad) * pin;
        const float py0 = c.y + std::sin(centreRad) * pin;
        const float px1 = c.x + std::cos(centreRad) * pout;
        const float py1 = c.y + std::sin(centreRad) * pout;
        g.setColour(kTickBloom.withAlpha(0.30f));
        g.drawLine(px0, py0, px1, py1, 4.6f);
        g.setColour(kTickLitCore);
        g.drawLine(px0, py0, px1, py1, 2.1f);
    }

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
    g.setColour(kValueChampagne);
    g.setFont(VesperaLookAndFeel::uiFont(12.0f));
    g.drawFittedText(formatAdvancedValue(control_, value), vr.toNearestInt(),
                     juce::Justification::centred, 1, 0.72f);
}

void AdvancedControlCell::drawChoice(juce::Graphics& g) const
{
    const int n = juce::jmax(1, control_.choices.size());
    const int cur = juce::jlimit(0, n - 1, juce::roundToInt(normalised()
                                                             * static_cast<float>(n - 1)));
    const auto text = choiceTextRect(kChoiceRowHeight);
    const auto groove = choiceGrooveRect(kChoiceRowHeight);

    for (int i = 0; i < n; ++i)
    {
        const juce::Rectangle<float> row(text.getX(),
                                         text.getY() + kChoiceRowHeight * static_cast<float>(i),
                                         text.getWidth(), kChoiceRowHeight);
        const bool active = i == cur;
        g.setColour(active ? kChoiceActive : kChoiceIdle);
        g.setFont(active ? VesperaLookAndFeel::boldFont(kChoiceFontSize)
                         : VesperaLookAndFeel::uiFont(kChoiceFontSize));
        g.drawFittedText(control_.choices[i], row.toNearestInt(),
                         juce::Justification::centredRight, 1, 0.82f);
    }

    // Recessed vertical brass groove with a round golden bead on the active option.
    const float grooveRadius = kChoiceGrooveWidth * 0.5f;
    g.setColour(juce::Colour(0xFF0D0B09));
    g.fillRoundedRectangle(groove, grooveRadius);
    g.setColour(layout_.brassDark.withAlpha(0.88f));
    g.drawRoundedRectangle(groove.reduced(0.5f), grooveRadius - 0.5f, 1.05f);
    g.setColour(juce::Colours::black.withAlpha(0.55f));
    g.fillRoundedRectangle(groove.reduced(2.2f).withTrimmedTop(1.5f), grooveRadius - 2.2f);
    const float beadY = groove.getY() + kChoiceRowHeight * (static_cast<float>(cur) + 0.5f);
    const float beadX = groove.getCentreX();
    const float br = kChoiceBeadDiameter * 0.5f;
    g.setColour(juce::Colours::black.withAlpha(0.64f));
    g.fillEllipse(beadX - br - 0.9f, beadY - br - 0.4f,
                  (br + 0.9f) * 2.0f, (br + 0.9f) * 2.0f);
    g.setColour(kChoiceActive);
    g.fillEllipse(beadX - br, beadY - br, br * 2.0f, br * 2.0f);
    g.setColour(layout_.champagne.withAlpha(0.88f));
    g.fillEllipse(beadX - br * 0.58f, beadY - br * 0.66f, br * 0.62f, br * 0.52f);
}

void AdvancedControlCell::drawMidiChannel(juce::Graphics& g) const
{
    const int cur = juce::jlimit(0, 16, juce::roundToInt(normalised() * 16.0f));
    const auto c = control_.center;
    const juce::Rectangle<float> cap(c.x - 62.0f, c.y - 16.0f, 124.0f, 32.0f);
    juce::ColourGradient capFill(juce::Colour(0xFF15110E), cap.getX(), cap.getY(),
                                 juce::Colour(0xFF0B0908), cap.getX(), cap.getBottom(), false);
    g.setGradientFill(capFill);
    g.fillRoundedRectangle(cap, 16.0f);
    g.setColour(layout_.brass.withAlpha(0.86f));
    g.drawRoundedRectangle(cap.reduced(0.6f), 15.6f, 1.2f);
    g.setColour(layout_.brassDark.withAlpha(0.42f));
    g.drawRoundedRectangle(cap.reduced(2.6f), 13.6f, 0.7f);
    auto arrow = [&](float ax, bool left)
    {
        const auto v = arrowTriangle(ax, c.y, left);
        juce::Path p;
        p.addTriangle(v[0].x, v[0].y, v[1].x, v[1].y, v[2].x, v[2].y);
        g.setColour(layout_.brass);
        g.fillPath(p);
    };
    arrow(cap.getX() + 15.0f, true);
    arrow(cap.getRight() - 15.0f, false);
    g.setColour(kChoiceActive);
    g.setFont(VesperaLookAndFeel::boldFont(12.5f));
    g.drawFittedText(control_.choices.isEmpty() ? juce::String(cur) : control_.choices[cur],
                     cap.withTrimmedLeft(26.0f).withTrimmedRight(26.0f).toNearestInt(),
                     juce::Justification::centred, 1, 0.68f);
}

void AdvancedControlCell::mouseDown(const juce::MouseEvent& e)
{
    if (e.mods.isPopupMenu())
    {
        if (onParamContextMenu)
            onParamContextMenu(control_.paramIndex, this,
                               canvasToPx(cellCanvasRect().expanded(2.0f)));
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
            const juce::Rectangle<float> cap(c.x - 62.0f, c.y - 16.0f, 124.0f, 32.0f);
            if (p.x < cap.getX() + 30.0f)
                cycleChoice(-1);
            else if (p.x > cap.getRight() - 30.0f)
                cycleChoice(1);
            else
                showChannelMenu();
            return;
        }
        const int idx = choiceIndexAt(p, kChoiceRowHeight);
        if (idx >= 0)
            setChoice(idx);
        choiceDragging_ = choiceGrooveRect(kChoiceRowHeight).expanded(5.0f, 2.0f).contains(p);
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
    if (choiceDragging_)
    {
        const int n = juce::jmax(1, control_.choices.size());
        const auto list = choiceListRect(kChoiceRowHeight);
        const float py = toBase(e.position).y;
        const int idx = juce::jlimit(0, n - 1,
            static_cast<int>(std::floor((py - list.getY()) / kChoiceRowHeight)));
        const int cur = juce::jlimit(0, n - 1, juce::roundToInt(normalised()
                                                                 * static_cast<float>(n - 1)));
        if (idx != cur)
            setChoice(idx);
        return;
    }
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
    if (choiceDragging_)
    {
        choiceDragging_ = false;
        return;
    }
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

void AdvancedControlCell::mouseEnter(const juce::MouseEvent&)
{
    if (! hover_ && (control_.type == "Float" || control_.type == "Bool"))
    {
        hover_ = true;
        markDirtyCell();
    }
}

void AdvancedControlCell::mouseExit(const juce::MouseEvent&)
{
    if (hover_)
    {
        hover_ = false;
        markDirtyCell();
    }
}

void AdvancedControlCell::showChannelMenu()
{
    juce::PopupMenu menu;
    const int cur = juce::jlimit(0, 16, juce::roundToInt(normalised() * 16.0f));
    for (int i = 0; i < 17; ++i)
        menu.addItem(i + 1, control_.choices.isEmpty() ? juce::String(i) : control_.choices[i],
                     true, i == cur);
    const auto c = control_.center;
    const juce::Rectangle<float> capCanvas(c.x - 62.0f, c.y - 16.0f, 124.0f, 32.0f);
    const auto itemPx = canvasToPx(capCanvas);
    auto options = VesperaLookAndFeel::menuOptions(getTopLevelComponent(), this, 200);
    if (! itemPx.isEmpty())
        options = options.withTargetScreenArea(localAreaToGlobal(itemPx));
    juce::Component::SafePointer<AdvancedControlCell> safe(this);
    menu.showMenuAsync(options, [safe](int result)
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

juce::Rectangle<float> ChromaAstrolabe::cacheCanvasRect() const noexcept
{
    const auto pr = layout_.advanced.rightPanelRect.toFloat();
    const auto tr = layout_.advanced.astroTitleRect.toFloat();
    const auto withTitle = pr.getUnion(tr.expanded(4.0f));
    const juce::Rectangle<float> fullZone(withTitle.getX(), 404.0f,
                                          withTitle.getWidth(), 686.0f - 404.0f);
    return withTitle.getUnion(fullZone);
}

juce::Rectangle<float> ChromaAstrolabe::cacheCanvasRectForTest() const noexcept
{
    return cacheCanvasRect();
}

juce::Rectangle<int> ChromaAstrolabe::panelPxRect() const noexcept
{
    const auto pr = cacheCanvasRect();
    const float sx = scaleX(*this, layout_), sy = scaleY(*this, layout_);
    return juce::Rectangle<float>(pr.getX() * sx, pr.getY() * sy,
                                  pr.getWidth() * sx, pr.getHeight() * sy)
        .getSmallestIntegerContainer().expanded(2).getIntersection(getLocalBounds());
}

void ChromaAstrolabe::ensureStaticCache(juce::Graphics& g, float dpiScale)
{
    const int viewW = getWidth();
    const int viewH = getHeight();
    const auto cr = cacheCanvasRect();
    const float sx = (layout_.canvasW > 0.0f) ? static_cast<float>(viewW) / layout_.canvasW : 1.0f;
    const float sy = (layout_.canvasH > 0.0f) ? static_cast<float>(viewH) / layout_.canvasH : 1.0f;
    const int px0 = static_cast<int>(std::floor(cr.getX() * sx * dpiScale));
    const int py0 = static_cast<int>(std::floor(cr.getY() * sy * dpiScale));
    const int px1 = static_cast<int>(std::ceil(cr.getRight() * sx * dpiScale));
    const int py1 = static_cast<int>(std::ceil(cr.getBottom() * sy * dpiScale));
    const int pw = juce::jmax(1, px1 - px0);
    const int ph = juce::jmax(1, py1 - py0);
    if (staticCache_.isValid() && staticCache_.getWidth() == pw && staticCache_.getHeight() == ph
        && std::abs(cachedDpiScale_ - dpiScale) <= 0.005f && cachedViewW_ == viewW
        && cachedViewH_ == viewH && cachedPhysX_ == px0 && cachedPhysY_ == py0)
        return;
    staticCache_ = juce::Image(juce::Image::RGB, pw, ph, false);
    {
        juce::Graphics gc(staticCache_);
        gc.addTransform(juce::AffineTransform::translation(
            static_cast<float>(-px0), static_cast<float>(-py0)));
        gc.addTransform(juce::AffineTransform::scale(sx * dpiScale, sy * dpiScale));
        juce::ColourGradient backdrop(kDrawerTop, 0.0f, layout_.advanced.topY,
                                      kDrawerBottom, 0.0f, layout_.canvasH, false);
        gc.setGradientFill(backdrop);
        gc.fillRect(cacheCanvasRect());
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
    const auto c = ca.astroCenter;
    const float R = ca.astroCompassRadius;
    const float Ri = ca.astroCompassInnerRadius;
    const float rn = ca.astroNoteRingRadius;
    const float noteR = ca.astroNoteMedallionRadius;
    const float hub = ca.astroHubRadius;

    drawRecessedPanel(g, pr);

    // Recessed parchment-glass compass field.
    const auto glass = ca.astroGlassRect.toFloat();
    {
        juce::ColourGradient vignette(juce::Colour(0xFF2A2016), c.x, c.y,
                                      juce::Colour(0xFF120E0B), c.x + glass.getWidth() * 0.54f,
                                      c.y + glass.getHeight() * 0.54f, true);
        g.setGradientFill(vignette);
        g.fillRoundedRectangle(glass, 6.0f);
        g.setColour(layout_.brassDark.withAlpha(0.20f));
        for (float rr : { 56.0f, 45.0f, 36.0f })
            g.drawEllipse(c.x - rr, c.y - rr, rr * 2.0f, rr * 2.0f, 0.7f);
        g.setColour(layout_.brass.withAlpha(0.13f));
        g.drawLine(c.x - 58.0f, c.y, c.x + 58.0f, c.y, 0.7f);
        g.drawLine(c.x, c.y - 58.0f, c.x, c.y + 58.0f, 0.7f);
        g.setColour(layout_.brassDark.withAlpha(0.62f));
        g.drawRoundedRectangle(glass.reduced(0.6f), 6.0f, 1.0f);
    }

    // Massive aged-brass compass ring (R=84 outer, Ri=66 inner), 60 engraved ticks.
    {
        juce::Path ring;
        ring.setUsingNonZeroWinding(false);
        ring.addEllipse(c.x - R, c.y - R, R * 2.0f, R * 2.0f);
        ring.addEllipse(c.x - Ri, c.y - Ri, Ri * 2.0f, Ri * 2.0f);
        juce::ColourGradient brassRing(juce::Colour(0xFF4A3620), c.x, c.y,
                                       juce::Colour(0xFF4A3620), c.x + R, c.y, true);
        brassRing.addColour(0.76, juce::Colour(0xFF4A3620));
        brassRing.addColour(0.80, juce::Colour(0xFF8A6739));
        brassRing.addColour(0.88, juce::Colour(0xFFD6B56F));
        brassRing.addColour(0.95, juce::Colour(0xFFE2C683));
        brassRing.addColour(1.0, juce::Colour(0xFF5A4226));
        g.setGradientFill(brassRing);
        g.fillPath(ring);
        g.setColour(juce::Colour(0xFF3A2A18));
        g.drawEllipse(c.x - R, c.y - R, R * 2.0f, R * 2.0f, 1.8f);
        g.setColour(layout_.brass.withAlpha(0.55f));
        g.drawEllipse(c.x - R + 1.6f, c.y - R + 1.6f, (R - 1.6f) * 2.0f, (R - 1.6f) * 2.0f, 0.8f);
        g.setColour(juce::Colour(0xFF352514));
        g.drawEllipse(c.x - Ri, c.y - Ri, Ri * 2.0f, Ri * 2.0f, 1.6f);
        g.setColour(layout_.brass.withAlpha(0.38f));
        g.drawEllipse(c.x - Ri - 1.2f, c.y - Ri - 1.2f, (Ri + 1.2f) * 2.0f, (Ri + 1.2f) * 2.0f, 0.8f);
        for (int i = 0; i < 60; ++i)
        {
            const float a = (-90.0f + static_cast<float>(i) * 6.0f) * kPi / 180.0f;
            const bool major = (i % 5 == 0);
            const float r0 = major ? 79.4f : 80.8f;
            const float r1 = major ? 83.2f : 82.3f;
            g.setColour(juce::Colour(0xFF332312).withAlpha(major ? 0.80f : 0.55f));
            g.drawLine(c.x + std::cos(a) * r0, c.y + std::sin(a) * r0,
                       c.x + std::cos(a) * r1, c.y + std::sin(a) * r1, major ? 1.25f : 0.8f);
        }
    }

    // Twelve engraved note medallions on the brass ring.
    for (int i = 0; i < 12; ++i)
    {
        const float a = (-90.0f + static_cast<float>(i) * 30.0f) * kPi / 180.0f;
        const float nx = c.x + std::cos(a) * rn;
        const float ny = c.y + std::sin(a) * rn;
        juce::ColourGradient medal(juce::Colour(0xFF34271A), nx, ny - noteR * 0.4f,
                                   juce::Colour(0xFF17110C), nx, ny + noteR, true);
        g.setGradientFill(medal);
        g.fillEllipse(nx - noteR, ny - noteR, noteR * 2.0f, noteR * 2.0f);
        g.setColour(juce::Colour(0xFFE0C27E).withAlpha(0.90f));
        g.drawEllipse(nx - noteR, ny - noteR, noteR * 2.0f, noteR * 2.0f, 1.05f);
        g.setColour(juce::Colour(0xFF1A120B).withAlpha(0.85f));
        g.drawEllipse(nx - noteR + 1.5f, ny - noteR + 1.5f, (noteR - 1.5f) * 2.0f, (noteR - 1.5f) * 2.0f, 0.6f);
        drawTrackedText(g, noteNameAt(layout_, i),
                        juce::Rectangle<float>(nx - noteR, ny - 7.0f, noteR * 2.0f, 14.0f),
                        VesperaLookAndFeel::boldFont(9.5f), kLabelIvory, 0.0f, 0.64f);
    }

    // Recessed central hub medallion.
    {
        juce::ColourGradient hubFill(juce::Colour(0xFF2A2118), c.x, c.y - hub * 0.35f,
                                     juce::Colour(0xFF130F0C), c.x, c.y + hub, true);
        g.setGradientFill(hubFill);
        g.fillEllipse(c.x - hub, c.y - hub, hub * 2.0f, hub * 2.0f);
        g.setColour(layout_.brass.withAlpha(0.90f));
        g.drawEllipse(c.x - hub, c.y - hub, hub * 2.0f, hub * 2.0f, 1.6f);
        g.setColour(layout_.brassDark.withAlpha(0.60f));
        g.drawEllipse(c.x - hub + 3.5f, c.y - hub + 3.5f, (hub - 3.5f) * 2.0f, (hub - 3.5f) * 2.0f, 0.8f);
    }

    // Clean bottom telemetry strip (no boxes, labels only; live values paint on top).
    const auto er = ca.astroEntropyRect.toFloat();
    g.setColour(kTelemetryMuted);
    g.setFont(VesperaLookAndFeel::boldFont(8.5f));
    g.drawText("ENTROPY", juce::Rectangle<float>(er.getX() + 2.0f, er.getY() + 24.0f,
                                                  er.getWidth() - 4.0f, 12.0f).toNearestInt(),
               juce::Justification::centredLeft, false);

    const auto kl = ca.astroKeyLockRect.toFloat();
    const juce::Rectangle<float> track(kl.getX() + 8.0f, kl.getY() + 5.0f,
                                       kl.getWidth() - 16.0f, 8.0f);
    g.setColour(juce::Colour(0xFF1A1612));
    g.fillRoundedRectangle(track, 4.0f);
    g.setColour(layout_.brassDark.withAlpha(0.82f));
    g.drawRoundedRectangle(track.reduced(0.4f), 4.0f, 0.8f);
    g.setColour(kTelemetryMuted);
    g.setFont(VesperaLookAndFeel::boldFont(8.5f));
    g.drawText("KEY LOCK", juce::Rectangle<float>(kl.getX(), kl.getY() + 24.0f,
                                                   kl.getWidth(), 12.0f).toNearestInt(),
               juce::Justification::centred, false);

    const auto dm = ca.astroDamperRect.toFloat();
    const float lx = dm.getCentreX();
    const float ly = dm.getY() + 9.0f;
    g.setColour(juce::Colour(0xFF1B1611));
    g.fillEllipse(lx - 7.0f, ly - 7.0f, 14.0f, 14.0f);
    g.setColour(layout_.brass.withAlpha(0.86f));
    g.drawEllipse(lx - 7.0f, ly - 7.0f, 14.0f, 14.0f, 1.2f);
    g.setColour(kTelemetryMuted);
    g.setFont(VesperaLookAndFeel::boldFont(8.5f));
    g.drawText("DAMPER", juce::Rectangle<float>(dm.getX(), dm.getY() + 24.0f,
                                                 dm.getWidth(), 12.0f).toNearestInt(),
               juce::Justification::centred, false);

    drawPanelTitle(g, pr, "CHROMA ASTROLABE", ca.astroTitleRect.toFloat());
}

void ChromaAstrolabe::paintLive(juce::Graphics& g) const
{
    const auto ca = layout_.advanced;
    const auto c = ca.astroCenter;
    const float Ri = ca.astroCompassInnerRadius;
    const float hub = ca.astroHubRadius;
    const auto& tel = telemetry_;

    // Active chord lines between strong pitch classes inside the inner disk.
    const float nodeRing = Ri * 0.78f;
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
            g.setColour(layout_.honey.withAlpha(0.18f + 0.34f * strength));
            g.drawLine(c.x + std::cos(ai) * nodeRing, c.y + std::sin(ai) * nodeRing,
                       c.x + std::cos(aj) * nodeRing, c.y + std::sin(aj) * nodeRing, 1.0f);
        }
    // Warm honey-gold nodes and spokes.
    for (int i = 0; i < 12; ++i)
    {
        const float a = (-90.0f + static_cast<float>(i) * 30.0f) * kPi / 180.0f;
        const float nx = c.x + std::cos(a) * nodeRing;
        const float ny = c.y + std::sin(a) * nodeRing;
        const float strength = juce::jlimit(0.0f, 1.0f,
            juce::jmax(tel.chroma[i], tel.g_str[i]));
        if (strength > 0.03f)
        {
            const float gr = 11.0f + 7.0f * strength;
            juce::ColourGradient glow(layout_.honey.withAlpha(0.44f * strength), nx, ny,
                                      layout_.honey.withAlpha(0.0f), nx + gr, ny, true);
            g.setGradientFill(glow);
            g.fillEllipse(nx - gr, ny - gr, gr * 2.0f, gr * 2.0f);
            g.setColour(layout_.champagne.withAlpha(0.55f + 0.45f * strength));
            g.fillEllipse(nx - 2.0f - 2.2f * strength, ny - 2.0f - 2.2f * strength,
                          4.0f + 4.4f * strength, 4.0f + 4.4f * strength);
        }
        g.setColour(layout_.brass.withAlpha(0.50f));
        g.drawLine(c.x + std::cos(a) * (hub + 1.0f), c.y + std::sin(a) * (hub + 1.0f),
                   c.x + std::cos(a) * (nodeRing - 4.0f),
                   c.y + std::sin(a) * (nodeRing - 4.0f), 0.7f);
    }

    // Central key label.
    const bool valid = telemetryValid(tel);
    if (valid)
    {
        g.setColour(layout_.ivory);
        g.setFont(VesperaLookAndFeel::displayFont(22.0f));
        g.drawFittedText(noteNameAt(layout_, keyTonic(tel)),
                         juce::Rectangle<float>(c.x - hub, c.y - 19.0f, hub * 2.0f, 24.0f).toNearestInt(),
                         juce::Justification::centred, 1, 0.66f);
        g.setColour(kTitleBrass);
        g.setFont(VesperaLookAndFeel::boldFont(9.5f).withExtraKerningFactor(0.12f));
        g.drawFittedText(keyIsMinor(tel) ? "MINOR" : "MAJOR",
                         juce::Rectangle<float>(c.x - hub, c.y + 6.0f, hub * 2.0f, 13.0f).toNearestInt(),
                         juce::Justification::centred, 1, 0.66f);
    }
    else
    {
        g.setColour(layout_.ivory);
        g.setFont(VesperaLookAndFeel::displayFont(22.0f));
        g.drawFittedText(juce::String::fromUTF8("\xE2\x80\x94"),
                         juce::Rectangle<float>(c.x - hub, c.y - 13.0f, hub * 2.0f, 26.0f).toNearestInt(),
                         juce::Justification::centred, 1, 0.66f);
    }

    // Left telemetry cell: H value (label is static).
    const auto er = ca.astroEntropyRect.toFloat();
    g.setColour(juce::Colour(0xFFEDE1CB));
    g.setFont(VesperaLookAndFeel::uiFont(14.0f));
    g.drawText("H " + juce::String(juce::jlimit(0.0f, 1.0f, tel.entropy), 2),
               juce::Rectangle<float>(er.getX() + 2.0f, er.getY() + 2.0f,
                                      er.getWidth() - 4.0f, 20.0f).toNearestInt(),
               juce::Justification::centredLeft, false);

    // Centre telemetry cell: recessed pill track with golden thumb (w_key).
    const auto kl = ca.astroKeyLockRect.toFloat();
    const juce::Rectangle<float> track(kl.getX() + 8.0f, kl.getY() + 5.0f,
                                       kl.getWidth() - 16.0f, 8.0f);
    const float wk = juce::jlimit(0.0f, 1.0f, tel.w_key);
    if (wk > 0.01f)
    {
        juce::ColourGradient fill(layout_.honey.withAlpha(0.25f), track.getX(), track.getY(),
                                  layout_.honey.withAlpha(0.58f), track.getRight(), track.getY(), false);
        g.setGradientFill(fill);
        g.fillRoundedRectangle(track.withWidth(juce::jmax(4.0f, track.getWidth() * wk)), 4.0f);
    }
    const float thumbX = track.getX() + track.getWidth() * wk;
    const float thumbY = track.getCentreY();
    g.setColour(juce::Colours::black.withAlpha(0.65f));
    g.fillEllipse(thumbX - 5.4f, thumbY - 4.2f, 10.8f, 10.8f);
    g.setColour(kChoiceActive);
    g.fillEllipse(thumbX - 4.5f, thumbY - 4.5f, 9.0f, 9.0f);
    g.setColour(layout_.champagne.withAlpha(0.9f));
    g.fillEllipse(thumbX - 2.5f, thumbY - 3.0f, 2.8f, 2.4f);

    // Right telemetry cell: recessed honey-gold damper lens.
    const auto dm = ca.astroDamperRect.toFloat();
    const float lx = dm.getCentreX();
    const float ly = dm.getY() + 9.0f;
    const float dg = juce::jlimit(0.0f, 1.0f, tel.damper_gate);
    if (dg > 0.01f)
    {
        juce::ColourGradient lens(layout_.honey.withAlpha(0.30f + 0.62f * dg), lx - 2.0f, ly - 2.0f,
                                  juce::Colour(0xFFE9B872).withAlpha(0.08f + 0.18f * dg),
                                  lx + 6.5f, ly + 6.5f, true);
        g.setGradientFill(lens);
        g.fillEllipse(lx - 6.0f, ly - 6.0f, 12.0f, 12.0f);
        g.setColour(layout_.champagne.withAlpha(0.78f * dg));
        g.fillEllipse(lx - 3.0f, ly - 3.6f, 3.8f, 2.8f);
    }
}

void ChromaAstrolabe::paint(juce::Graphics& g)
{
    const auto clipCanvas = clipCanvasFromGraphics(g, *this, layout_);
    const auto panel = cacheCanvasRect();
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
    const auto prBase = layout_.advanced.rightPanelRect.toFloat()
                            .getUnion(layout_.advanced.midiTitleRect.toFloat().expanded(4.0f));
    const auto pr = prBase.getUnion(juce::Rectangle<float>(
        prBase.getX(), 404.0f, prBase.getWidth(), 686.0f - 404.0f));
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
    const auto boundsBase = pr.getUnion(layout_.advanced.midiTitleRect.toFloat().expanded(4.0f));
    const auto bounds = boundsBase.getUnion(juce::Rectangle<float>(
        boundsBase.getX(), 404.0f, boundsBase.getWidth(), 686.0f - 404.0f));
    if (! bounds.expanded(4.0f).intersects(clipCanvas))
        return;
    const auto& ca = layout_.advanced;
    const juce::Graphics::ScopedSaveState save(g);
    beginScaled(g, *this, layout_);

    drawRecessedPanel(g, pr);

    const auto table = ca.midiTableRect.toFloat();
    const auto header = ca.midiHeaderRect.toFloat();
    const float colX[3] = { ca.midiColumnX[0], ca.midiColumnX[1], ca.midiColumnX[2] };
    const char* headers[3] = { "CC", "PARAMETER", "VALUE" };
    g.setFont(VesperaLookAndFeel::boldFont(9.5f).withExtraKerningFactor(0.06f));
    g.setColour(juce::Colour(0xFFA6967C));
    for (int i = 0; i < 3; ++i)
    {
        const float x = colX[i];
        const float w = i == 2 ? (table.getRight() - x) : (colX[i + 1] - x - 6.0f);
        g.drawText(headers[i], juce::Rectangle<float>(x, header.getY(), w, header.getHeight()).toNearestInt(),
                   juce::Justification::centredLeft, false);
    }
    const float headerLineY = header.getBottom() + 2.0f;
    g.setColour(layout_.brassDark.withAlpha(0.62f));
    g.drawLine(table.getX(), headerLineY, table.getRight(), headerLineY, 0.9f);

    Row rows[8];
    const int nRows = collectRows(rows, juce::jmin(8, ca.midiVisibleRows));
    const float rowH = ca.midiRowHeight;
    const float rowsTop = header.getBottom() + 4.0f;
    const int learnTarget = processor_.midiRouter().learnTarget();
    for (int r = 0; r < nRows; ++r)
    {
        const float y = rowsTop + static_cast<float>(r) * rowH;
        const juce::Rectangle<float> rowRect(table.getX() - 4.0f, y, table.getWidth() + 8.0f, rowH - 1.0f);
        const bool selected = rows[r].cc == selectedCc_;
        if ((r & 1) != 0)
        {
            g.setColour(juce::Colours::white.withAlpha(0.035f));
            g.fillRoundedRectangle(rowRect, 3.0f);
        }
        if (selected)
        {
            g.setColour(layout_.honey.withAlpha(0.15f));
            g.fillRoundedRectangle(rowRect, 3.0f);
            g.setColour(kChoiceActive);
            g.fillRoundedRectangle(rowRect.withWidth(2.2f), 1.0f);
        }
        const int pIdx = juce::jlimit(0, static_cast<int>(kParamCount) - 1, rows[r].param);
        const auto& spec = kParamSpecs[static_cast<std::size_t>(pIdx)];
        g.setColour(kLabelIvory);
        g.setFont(VesperaLookAndFeel::uiFont(11.5f));
        g.drawFittedText("CC " + juce::String(rows[r].cc),
                         juce::Rectangle<float>(colX[0], y, colX[1] - colX[0] - 8.0f, rowH - 1.0f).toNearestInt(),
                         juce::Justification::centredLeft, 1, 0.75f);
        const bool learning = learnTarget == rows[r].param;
        g.setColour(learning || selected ? kChoiceActive : kLabelIvory);
        g.setFont(learning ? VesperaLookAndFeel::boldFont(11.5f) : VesperaLookAndFeel::uiFont(11.5f));
        g.drawFittedText(spec.displayName,
                         juce::Rectangle<float>(colX[1], y, colX[2] - colX[1] - 8.0f, rowH - 1.0f).toNearestInt(),
                         juce::Justification::centredLeft, 1, 0.68f);
        const auto* raw = processor_.parameters().getRawParameterValue(spec.id);
        const float rawVal = raw != nullptr ? raw->load() : spec.defaultValue;
        g.setColour(kValueChampagne.withAlpha(0.90f));
        g.setFont(VesperaLookAndFeel::uiFont(11.5f));
        g.drawFittedText(formatParamValue(spec, rawVal),
                         juce::Rectangle<float>(colX[2], y, juce::jmax(24.0f, table.getRight() - colX[2]),
                                                rowH - 1.0f).toNearestInt(),
                         juce::Justification::centredLeft, 1, 0.60f);
    }
    if (nRows == 0)
    {
        g.setColour(kLabelIvory.withAlpha(0.58f));
        g.setFont(VesperaLookAndFeel::uiFont(10.5f));
        g.drawFittedText("No MIDI CC mappings",
                         juce::Rectangle<float>(table.getX(), rowsTop, table.getWidth(), 36.0f).toNearestInt(),
                         juce::Justification::centred, 1, 0.8f);
    }

    auto drawButton = [&](const UiRect& rr, const juce::String& label, bool enabled)
    {
        const auto r = rr.toFloat();
        juce::ColourGradient fill(enabled ? juce::Colour(0xFF31291F) : juce::Colour(0xFF1A1714),
                                  r.getX(), r.getY(),
                                  enabled ? juce::Colour(0xFF1D1813) : juce::Colour(0xFF141210),
                                  r.getX(), r.getBottom(), false);
        g.setGradientFill(fill);
        g.fillRoundedRectangle(r, 6.0f);
        g.setColour((enabled ? layout_.brass : layout_.brassDark).withAlpha(enabled ? 0.85f : 0.55f));
        g.drawRoundedRectangle(r.reduced(0.6f), 5.6f, 1.15f);
        g.setColour(enabled ? kLabelIvory : kLabelIvory.withAlpha(0.42f));
        g.setFont(VesperaLookAndFeel::boldFont(10.0f));
        g.drawFittedText(label, r.toNearestInt(), juce::Justification::centred, 1, 0.75f);
    };
    drawButton(ca.midiClearSelectedRect, "Clear Selected", selectedCc_ >= 0 && nRows > 0);
    drawButton(ca.midiClearAllRect, "Clear All", processor_.midiRouter().mappingCount() > 0);

    const auto hint = ca.midiHintRect.toFloat();
    const int learnT = processor_.midiRouter().learnTarget();
    if (learnT >= 0 && learnT < static_cast<int>(kParamCount))
    {
        drawTrackedText(g, "LEARN: " + juce::String(kParamSpecs[static_cast<std::size_t>(learnT)].displayName)
                           + " - move a CC controller",
                        hint, VesperaLookAndFeel::boldFont(9.2f), layout_.honey, 0.01f, 0.72f);
    }
    else
    {
        drawTrackedText(g, "Right-click any knob: MIDI Learn (CC)", hint,
                        VesperaLookAndFeel::uiFont(9.2f), kLabelIvory.withAlpha(0.68f), 0.0f, 0.74f);
    }

    drawPanelTitle(g, pr, "MIDI CC LEARN MAP", ca.midiTitleRect.toFloat());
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
    const float rowsTop = ca.midiHeaderRect.y + ca.midiHeaderRect.h + 4.0f;
    if (p.y >= rowsTop && p.x >= ca.midiTableRect.x - 2.0f
        && p.x <= ca.midiTableRect.x + ca.midiTableRect.w + 2.0f)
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
    // Clean even soft veil over the upper console; no dark seam or border above the tabs.
    {
        juce::ColourGradient veil(juce::Colours::black.withAlpha(0.28f * progress_), 0.0f, 0.0f,
                                  juce::Colours::black.withAlpha(0.24f * progress_), 0.0f, topY, false);
        g.setGradientFill(veil);
        g.fillRect(0.0f, 0.0f, layout_.canvasW, topY);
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
        cell->onParamContextMenu = [this](int idx, juce::Component* target,
                                          juce::Rectangle<int> localRect)
        {
            if (onParamContextMenu)
                onParamContextMenu(idx, target, localRect);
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
    prevSlideTopPx_ = currentTopLogicalView();
    lastSlideTopPx_ = prevSlideTopPx_;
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
    chevronHoverAlpha_ = 0.0f;
    chevronHoverTarget_ = false;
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
    prevSlideTopPx_ = currentTopLogicalView();
    lastSlideTopPx_ = prevSlideTopPx_;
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
    chevronHoverAlpha_ = 0.0f;
    chevronHoverTarget_ = false;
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
    prevSlideTopPx_ = lastSlideTopPx_;
    if (slidingOpen_)
        progress_ = juce::jmin(1.0f, progress_ + step);
    else
        progress_ = juce::jmax(0.0f, progress_ - step);
    lastSlideTopPx_ = currentTopLogicalView();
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
        if (! chevronAnimating())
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

void AdvancedDrawer::setChevronHover(bool hover)
{
    if (hover == chevronHoverTarget_)
        return;
    chevronHoverTarget_ = hover;
    if (! isTimerRunning() && (chevronHoverTarget_ || chevronHoverAlpha_ > 0.0f))
    {
        lastTickMs_ = juce::Time::getMillisecondCounterHiRes();
        startTimerHz(60);
    }
    else if (! isTimerRunning() && ! chevronHoverTarget_ && chevronHoverAlpha_ <= 0.0f)
    {
        return;
    }
    if (chevronHoverAlpha_ >= 0.9999f && chevronHoverTarget_)
        chevronHoverAlpha_ = 1.0f;
}

void AdvancedDrawer::repaintChevronDirty()
{
    const auto px = canvasToPx(chevronGlowDirtyRectForTest());
    if (px.isEmpty())
        return;
    lastDirty_.clear();
    lastDirty_.add(px);
    repaint(px);
}

void AdvancedDrawer::advanceChevron(float dtSeconds)
{
    const float targetVal = chevronHoverTarget_ ? 1.0f : 0.0f;
    if (std::abs(chevronHoverAlpha_ - targetVal) <= 1e-5f)
        return;
    const float step = dtSeconds / kChevronFadeSeconds;
    float next = chevronHoverTarget_ ? juce::jmin(1.0f, chevronHoverAlpha_ + step)
                                     : juce::jmax(0.0f, chevronHoverAlpha_ - step);
    if (std::abs(next - targetVal) < 1e-4f)
        next = targetVal;
    if (std::abs(next - chevronHoverAlpha_) <= 1e-6f)
        return;
    chevronHoverAlpha_ = next;
    repaintChevronDirty();
}

float AdvancedDrawer::advanceChevronForTest(float dtSeconds)
{
    advanceChevron(dtSeconds);
    if (! animating_ && ! chevronAnimating())
        stopTimer();
    return chevronHoverAlpha_;
}

void AdvancedDrawer::timerCallback()
{
    const double now = juce::Time::getMillisecondCounterHiRes();
    const float dt = static_cast<float>(juce::jlimit(0.001, 0.05, (now - lastTickMs_) / 1000.0));
    lastTickMs_ = now;
    if (animating_)
        advanceAnimation(dt);
    advanceChevron(dt);
    if (! animating_ && ! chevronAnimating())
        stopTimer();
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
    const int physH = juce::jmax(1, juce::roundToInt(static_cast<float>(viewH) * dpiScale));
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
    const float bottomY = layout_.canvasH;
    const float bodyH = bottomY - topY;
    const float W = layout_.canvasW;

    // Flat warm matte obsidian-graphite body: strict full-width top line, no corner gaps.
    // The drawer covers the full window down to y=720 (no exposed native bottom strip).
    {
        juce::ColourGradient fill(kDrawerTop, 0.0f, topY, kDrawerBottom, 0.0f, bottomY, false);
        g.setGradientFill(fill);
        g.fillRect(0.0f, topY, W, bodyH);
    }

    {
        const juce::Graphics::ScopedSaveState clip(g);
        g.reduceClipRegion(juce::Rectangle<int>(0, static_cast<int>(std::floor(topY)),
                                                 static_cast<int>(std::ceil(W)),
                                                 static_cast<int>(std::ceil(bodyH))));
        // Delicate side vignette matching the console plate.
        {
            juce::ColourGradient left(juce::Colours::black.withAlpha(0.30f), 0.0f, 0.0f,
                                      juce::Colours::black.withAlpha(0.0f), 76.0f, 0.0f, false);
            g.setGradientFill(left);
            g.fillRect(0.0f, topY, 76.0f, bodyH);
            juce::ColourGradient right(juce::Colours::black.withAlpha(0.30f), W, 0.0f,
                                       juce::Colours::black.withAlpha(0.0f), W - 76.0f, 0.0f, false);
            g.setGradientFill(right);
            g.fillRect(W - 76.0f, topY, 76.0f, bodyH);
        }
        // Tab band background.
        {
            juce::ColourGradient band(juce::Colour(0xFF1B1713), 0.0f, topY + 1.0f,
                                      juce::Colour(0xFF100E0C), 0.0f, topY + 38.0f, false);
            g.setGradientFill(band);
            g.fillRect(0.0f, topY + 1.0f, W, 37.0f);
        }
        g.setColour(layout_.brassDark.withAlpha(0.70f));
        g.fillRect(0.0f, ca.separatorY, W, 1.0f);

        // Faded vertical brass grid separators between control columns.
        {
            std::array<float, 4> cols { 0.0f, 0.0f, 0.0f, 0.0f };
            int nCols = 0;
            for (int i = 0; i < ca.controlCount && i < 36; ++i)
            {
                const auto& c = ca.controls[static_cast<std::size_t>(i)];
                if (c.tabIndex != activeTab_)
                    continue;
                bool seen = false;
                for (int j = 0; j < nCols; ++j)
                    if (std::abs(cols[static_cast<std::size_t>(j)] - c.center.x) < 1.0f)
                        seen = true;
                if (! seen && nCols < 4)
                    cols[static_cast<std::size_t>(nCols++)] = c.center.x;
            }
            std::sort(cols.begin(), cols.begin() + nCols);
            auto fadeLine = [&](float x, float y0, float y1, juce::Colour base, float alphaMid, float width)
            {
                juce::ColourGradient grad(base.withAlpha(0.0f), 0.0f, y0,
                                          base.withAlpha(0.0f), 0.0f, y1, false);
                grad.addColour(0.14, base.withAlpha(alphaMid * 0.72f));
                grad.addColour(0.50, base.withAlpha(alphaMid));
                grad.addColour(0.86, base.withAlpha(alphaMid * 0.72f));
                g.setGradientFill(grad);
                g.fillRect(x - width * 0.5f, y0, width, y1 - y0);
            };
            for (int j = 1; j < nCols; ++j)
                fadeLine((cols[static_cast<std::size_t>(j - 1)] + cols[static_cast<std::size_t>(j)]) * 0.5f,
                         ca.contentRect.y + 4.0f, ca.contentRect.y + ca.contentRect.h - 4.0f,
                         layout_.brass, 0.21f, 1.1f);
            if (ca.tabs[static_cast<std::size_t>(juce::jlimit(0, 4, activeTab_))].rightPanel != "none")
                fadeLine(ca.rightPanelRect.x - 9.0f, ca.contentRect.y + 2.0f,
                         ca.contentRect.y + ca.contentRect.h - 2.0f, layout_.brass, 0.40f, 1.25f);
        }

        // Five equal tabs: active tab illuminated by an upward amber-gold spotlight beam.
        for (const auto& t : ca.tabs)
        {
            const bool active = t.index == activeTab_;
            const auto tr = t.rect.toFloat();
            if (active)
            {
                // Elliptical radial spotlight radiating upward from the bottom accent.
                {
                    const juce::Graphics::ScopedSaveState beamState(g);
                    g.reduceClipRegion(tr.toNearestInt());
                    const float rx = tr.getWidth() * 0.64f;
                    const float ry = tr.getHeight() * 1.18f;
                    g.addTransform(juce::AffineTransform::translation(tr.getCentreX(), tr.getBottom()));
                    g.addTransform(juce::AffineTransform::scale(rx, ry));
                    juce::ColourGradient beam(juce::Colour(0xFFF2C46D).withAlpha(0.50f), 0.0f, 0.0f,
                                              juce::Colour(0xFFD8A24A).withAlpha(0.0f), 1.0f, 0.0f, true);
                    beam.addColour(0.40, juce::Colour(0xFFE8B55C).withAlpha(0.20f));
                    beam.addColour(0.72, juce::Colour(0xFFD9A44E).withAlpha(0.06f));
                    g.setGradientFill(beam);
                    g.fillEllipse(-1.0f, -1.0f, 2.0f, 2.0f);
                }
                // Thin gold light accent fading toward the tab's left/right edges.
                {
                    juce::ColourGradient accent(layout_.honey.withAlpha(0.0f), tr.getX() + 10.0f, 0.0f,
                                                layout_.honey.withAlpha(0.0f), tr.getRight() - 10.0f, 0.0f, false);
                    accent.addColour(0.24, layout_.honey.withAlpha(0.30f));
                    accent.addColour(0.50, juce::Colour(0xFFF4CF86).withAlpha(0.96f));
                    accent.addColour(0.76, layout_.honey.withAlpha(0.30f));
                    g.setGradientFill(accent);
                    g.fillRect(tr.getX() + 10.0f, tr.getBottom() - 2.6f, tr.getWidth() - 20.0f, 2.6f);
                }
            }
            drawTrackedText(g, t.title, t.labelRect.toFloat(),
                            VesperaLookAndFeel::boldFont(active ? 12.3f : 12.0f),
                            active ? kTabActive : kTabIdle, 0.035f, 0.68f);
            if (t.index > 0)
            {
                g.setColour(juce::Colours::black.withAlpha(0.55f));
                g.fillRect(tr.getX() + 0.8f, tr.getY() + 9.0f, 1.0f, tr.getHeight() - 18.0f);
                g.setColour(layout_.brass.withAlpha(0.58f));
                g.fillRect(tr.getX(), tr.getY() + 9.0f, 1.0f, tr.getHeight() - 18.0f);
            }
        }
    }

    drawCollapseButton(g);

    // Strict straight brass hairline from the left to the right window edge.
    g.setColour(layout_.brass.withAlpha(0.88f));
    g.fillRect(0.0f, topY, W, 1.25f);
}

void AdvancedDrawer::drawCollapseButton(juce::Graphics& g)
{
    const float cx = kChevronCenterX;
    const float cy = kChevronCenterY;
    const float raw = juce::jlimit(0.0f, 1.0f, chevronHoverAlpha_);
    const float e = raw * raw * (3.0f - 2.0f * raw);
    const juce::Colour champagne(0xFFF6D594);

    if (e > 0.001f)
    {
        // 1) Ultra-soft horizontal light trail along the wings (rx=115, ry=8).
        {
            const juce::Graphics::ScopedSaveState save(g);
            g.addTransform(juce::AffineTransform::translation(cx, cy));
            g.addTransform(juce::AffineTransform::scale(115.0f, 8.0f));
            juce::ColourGradient trail(champagne.withAlpha(0.24f * e), 0.0f, 0.0f,
                                       champagne.withAlpha(0.0f), 1.0f, 0.0f, true);
            trail.addColour(0.42, champagne.withAlpha(0.11f * e));
            trail.addColour(0.75, champagne.withAlpha(0.03f * e));
            g.setGradientFill(trail);
            g.fillEllipse(-1.0f, -1.0f, 2.0f, 2.0f);
        }
        // 2) Delicate central vertically-elongated halo under the chevron (rx=26, ry=13).
        {
            const juce::Graphics::ScopedSaveState save(g);
            g.addTransform(juce::AffineTransform::translation(cx, cy));
            g.addTransform(juce::AffineTransform::scale(26.0f, 13.0f));
            juce::ColourGradient halo(champagne.withAlpha(0.20f * e), 0.0f, 0.0f,
                                      champagne.withAlpha(0.0f), 1.0f, 0.0f, true);
            halo.addColour(0.35, champagne.withAlpha(0.07f * e));
            halo.addColour(0.72, champagne.withAlpha(0.015f * e));
            g.setGradientFill(halo);
            g.fillEllipse(-1.0f, -1.0f, 2.0f, 2.0f);
        }
    }

    // Horizontal brass hairlines: smooth morph idle (420..462 / 498..540) to
    // hover champagne lines fading to alpha 0 at +/-125 px.
    const float lineY = cy - 0.5f;
    const float lineH = 1.1f + 0.15f * e;
    const auto lineCol = layout_.brass.interpolatedWith(champagne, e);
    const float lineAlpha = 0.62f + 0.16f * e;
    {
        const float xL0 = 420.0f + ((cx - kChevronWingHalfLen) - 420.0f) * e;
        const float xL1 = 462.0f;
        juce::ColourGradient left(lineCol.withAlpha(0.0f), xL0, 0.0f,
                                  lineCol.withAlpha(lineAlpha), xL1, 0.0f, false);
        g.setGradientFill(left);
        g.fillRect(xL0, lineY, xL1 - xL0, lineH);
        const float xR0 = 498.0f;
        const float xR1 = 540.0f + ((cx + kChevronWingHalfLen) - 540.0f) * e;
        juce::ColourGradient right(lineCol.withAlpha(lineAlpha), xR0, 0.0f,
                                   lineCol.withAlpha(0.0f), xR1, 0.0f, false);
        g.setGradientFill(right);
        g.fillRect(xR0, lineY, xR1 - xR0, lineH);
    }

    juce::Path chevron;
    chevron.startNewSubPath(cx - kChevronHalfW, cy - kChevronHalfH);
    chevron.lineTo(cx, cy + kChevronHalfH);
    chevron.lineTo(cx + kChevronHalfW, cy - kChevronHalfH);
    if (e > 0.001f)
    {
        // 3) Optical bloom under a crisp champagne chevron.
        g.setColour(juce::Colour(0xFFF6CE7E).withAlpha(0.20f * e));
        g.strokePath(chevron, juce::PathStrokeType(3.4f, juce::PathStrokeType::curved,
                                                   juce::PathStrokeType::rounded));
    }
    const auto chevCol = layout_.brass.interpolatedWith(juce::Colour(0xFFFAE6BA), e);
    const float chevW = 1.6f + 0.05f * e;
    g.setColour(chevCol);
    g.strokePath(chevron, juce::PathStrokeType(chevW, juce::PathStrokeType::curved,
                                               juce::PathStrokeType::rounded));
}

juce::Rectangle<float> AdvancedDrawer::collapseHitRectForTest() const noexcept
{
    return { kCollapseHitX, kCollapseHitY, kCollapseHitW, kCollapseHitH };
}

juce::Rectangle<float> AdvancedDrawer::chevronBoundsForTest() const noexcept
{
    return { kChevronCenterX - kChevronHalfW - 2.0f,
             kChevronCenterY - kChevronHalfH - 2.0f,
             kChevronHalfW * 2.0f + 4.0f, kChevronHalfH * 2.0f + 4.0f };
}

juce::Rectangle<float> AdvancedDrawer::chevronGlowDirtyRectForTest() const noexcept
{
    return { kChevronGlowDirtyX, kChevronGlowDirtyY,
             kChevronGlowDirtyW, kChevronGlowDirtyH };
}

void AdvancedDrawer::paint(juce::Graphics& g)
{
    if (animating_)
    {
        const float dpiScale = graphicsDpiScale(g);
        const int viewW = juce::jmax(1, getWidth());
        const int viewH = juce::jmax(1, getHeight());
        const int physW = juce::jmax(1, juce::roundToInt(static_cast<float>(viewW) * dpiScale));
        const int physH = juce::jmax(1, juce::roundToInt(static_cast<float>(viewH) * dpiScale));
        if (! slideSnapshot_.isValid() || std::abs(snapshotDpiScale_ - dpiScale) > 0.005f
            || snapshotPhysW_ != physW || snapshotPhysH_ != physH)
            buildSlideSnapshot(dpiScale);
        const int physY = juce::roundToInt(currentTopLogicalView() * dpiScale);
        blitPhysicalImage(g, slideSnapshot_, 0, physY, dpiScale);
        return;
    }
    if (! openTarget_ || progress_ < 0.999f)
        return;
    paintChrome(g);
}

juce::String AdvancedDrawer::getTooltip()
{
    return chevronHoverTarget_ ? "Close Advanced Panel" : juce::String();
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
    if (collapseHitRectForTest().contains(p))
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

void AdvancedDrawer::mouseMove(const juce::MouseEvent& e)
{
    if (animating_)
        return;
    const auto p = toBase(e.position);
    setChevronHover(collapseHitRectForTest().contains(p));
}

void AdvancedDrawer::mouseExit(const juce::MouseEvent&)
{
    setChevronHover(false);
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
