#include "vespera_look_and_feel.h"

#include <BinaryData.h>

namespace vespera
{
const juce::Colour VesperaLookAndFeel::obsidian = juce::Colour(0xFF151311);
const juce::Colour VesperaLookAndFeel::walnut = juce::Colour(0xFF261A13);
const juce::Colour VesperaLookAndFeel::brass = juce::Colour(0xFFC5A265);
const juce::Colour VesperaLookAndFeel::ivory = juce::Colour(0xFFE8DCC8);
const juce::Colour VesperaLookAndFeel::dim = juce::Colour(0xFFA99777);

namespace
{
juce::Typeface::Ptr loadTypeface(const char* data, int size)
{
    return juce::Typeface::createSystemTypefaceFor(data, static_cast<size_t>(size));
}

const juce::Colour kMenuGraphite (0xFF181512);
const juce::Colour kMenuBrass (0xFFC5A265);
const juce::Colour kMenuBrassDark (0xFF8C6A3F);
const juce::Colour kMenuAmber (0xFFE9B872);
const juce::Colour kMenuText (0xFFE8DCC8);
const juce::Colour kMenuHighlightText (0xFFF4E9D2);
const juce::Colour kMenuDisabled (0xFF7A6E5E);
} // namespace

VesperaLookAndFeel::VesperaLookAndFeel()
{
    setColour(juce::ResizableWindow::backgroundColourId, obsidian);
    setColour(juce::Label::textColourId, ivory);
    setColour(juce::TextButton::textColourOffId, ivory);

    setColour(juce::PopupMenu::backgroundColourId, juce::Colour(0xF2181512));
    setColour(juce::PopupMenu::textColourId, kMenuText);
    setColour(juce::PopupMenu::headerTextColourId, kMenuBrass);
    setColour(juce::PopupMenu::highlightedBackgroundColourId, juce::Colour(0x29E9B872));
    setColour(juce::PopupMenu::highlightedTextColourId, kMenuHighlightText);

    setColour(juce::TextEditor::backgroundColourId, juce::Colour(0xFF0F0D0B));
    setColour(juce::TextEditor::textColourId, ivory);
    setColour(juce::TextEditor::outlineColourId, kMenuBrassDark);
    setColour(juce::TextEditor::focusedOutlineColourId, kMenuBrass);
    setColour(juce::TextEditor::highlightColourId, juce::Colour(0x40E9B872));
    setColour(juce::TextEditor::highlightedTextColourId, juce::Colour(0xFFF4E9D2));
    setColour(juce::CaretComponent::caretColourId, kMenuAmber);
}

juce::PopupMenu::Options VesperaLookAndFeel::menuOptions(juce::Component* parent,
                                                         juce::Component* target,
                                                         int minimumWidth)
{
    auto options = juce::PopupMenu::Options();
    if (parent != nullptr)
        options = options.withParentComponent(parent);
    if (target != nullptr)
        options = options.withTargetComponent(target);
    if (minimumWidth > 0)
        options = options.withMinimumWidth(minimumWidth);
    return options;
}

void VesperaLookAndFeel::configureMenu(juce::PopupMenu& menu)
{
    // Menu styling is owned centrally by VesperaLookAndFeel colour IDs and
    // drawPopupMenu* overrides; this hook exists for call-site symmetry.
    juce::ignoreUnused(menu);
}

void VesperaLookAndFeel::drawTooltip(juce::Graphics& g, const juce::String& text,
                                     int width, int height)
{
    const juce::Rectangle<float> r(0.0f, 0.0f, static_cast<float>(width),
                                   static_cast<float>(height));
    g.setColour(obsidian.withAlpha(0.96f));
    g.fillRoundedRectangle(r, 5.0f);
    g.setColour(brass.withAlpha(0.72f));
    g.drawRoundedRectangle(r.reduced(0.5f), 5.0f, 1.0f);
    g.setColour(ivory);
    g.setFont(uiFont(11.0f));
    g.drawFittedText(text, r.toNearestInt().reduced(8, 2), juce::Justification::centred, 2, 0.85f);
}

void VesperaLookAndFeel::drawPopupMenuBackground(juce::Graphics& g, int width, int height)
{
    const juce::Rectangle<float> r(0.5f, 0.5f, static_cast<float>(width) - 1.0f,
                                   static_cast<float>(height) - 1.0f);
    if (r.getWidth() <= 1.0f || r.getHeight() <= 1.0f)
        return;
    g.setColour(kMenuGraphite);
    g.fillRoundedRectangle(r, 8.0f);
    {
        juce::ColourGradient sheen(juce::Colour(0x14FFFFFF), r.getCentreX(), r.getY(),
                                   juce::Colour(0x00000000), r.getCentreX(), r.getBottom(), false);
        g.setGradientFill(sheen);
        g.fillRoundedRectangle(r.reduced(2.0f), 6.5f);
    }
    g.setColour(kMenuBrass.withAlpha(0.85f));
    g.drawRoundedRectangle(r.reduced(0.6f), 8.0f, 1.2f);
    g.setColour(kMenuBrassDark.withAlpha(0.45f));
    g.drawRoundedRectangle(r.reduced(4.0f), 5.5f, 0.8f);
}

void VesperaLookAndFeel::drawPopupMenuItem(juce::Graphics& g,
                                           const juce::Rectangle<int>& area,
                                           bool isSeparator, bool isActive, bool isHighlighted,
                                           bool isTicked, bool hasSubMenu,
                                           const juce::String& text,
                                           const juce::String& shortcutKeyText,
                                           const juce::Drawable* icon,
                                           const juce::Colour* textColour)
{
    const juce::Rectangle<float> r = area.toFloat();
    if (isSeparator)
    {
        const float y = r.getCentreY();
        juce::ColourGradient line(kMenuBrass.withAlpha(0.0f), r.getX() + 12.0f, y,
                                  kMenuBrass.withAlpha(0.0f), r.getRight() - 12.0f, y, false);
        line.addColour(0.5, kMenuBrass.withAlpha(0.35f));
        g.setGradientFill(line);
        g.fillRect(r.getX() + 12.0f, y - 0.5f, juce::jmax(0.0f, r.getWidth() - 24.0f), 1.0f);
        return;
    }

    if (isHighlighted && isActive)
    {
        g.setColour(kMenuAmber.withAlpha(0.16f));
        g.fillRoundedRectangle(r.reduced(4.0f, 1.0f), 4.0f);
        g.setColour(kMenuAmber.withAlpha(0.92f));
        g.fillRoundedRectangle(r.getX() + 5.0f, r.getY() + 4.0f, 2.0f,
                               juce::jmax(0.0f, r.getHeight() - 8.0f), 1.0f);
    }

    juce::Colour col = isActive ? kMenuText : kMenuDisabled;
    if (textColour != nullptr)
        col = *textColour;
    if (isHighlighted && isActive)
        col = kMenuHighlightText;
    g.setColour(col);
    g.setFont(uiFont(12.5f));

    const float textX = r.getX() + 30.0f;
    const float rightPad = hasSubMenu ? 28.0f : 12.0f;
    const juce::Rectangle<int> textArea = r.withTrimmedLeft(30).withTrimmedRight(
        hasSubMenu ? 28 : 12).toNearestInt();
    juce::ignoreUnused(textX, rightPad);
    g.drawFittedText(text, textArea, juce::Justification::centredLeft, 1, 0.86f);

    if (icon != nullptr && isActive)
        icon->drawWithin(g, r.withTrimmedLeft(8.0f).withWidth(18.0f).reduced(4.0f, 0.0f),
                         juce::RectanglePlacement::centred, 1.0f);

    if (isTicked)
    {
        const float cx = r.getX() + 15.0f;
        const float cy = r.getCentreY();
        juce::Path tick;
        tick.startNewSubPath(cx - 4.0f, cy + 0.4f);
        tick.lineTo(cx - 1.2f, cy + 3.2f);
        tick.lineTo(cx + 4.2f, cy - 3.4f);
        g.setColour(isActive ? kMenuBrass : kMenuDisabled);
        g.strokePath(tick, juce::PathStrokeType(1.7f, juce::PathStrokeType::curved,
                                                juce::PathStrokeType::rounded));
    }

    if (hasSubMenu)
    {
        const float cx = r.getRight() - 14.0f;
        const float cy = r.getCentreY();
        juce::Path arrow;
        arrow.startNewSubPath(cx - 2.4f, cy - 4.2f);
        arrow.lineTo(cx + 2.2f, cy);
        arrow.lineTo(cx - 2.4f, cy + 4.2f);
        g.setColour(isActive ? kMenuBrass : kMenuDisabled);
        g.strokePath(arrow, juce::PathStrokeType(1.5f, juce::PathStrokeType::curved,
                                                 juce::PathStrokeType::rounded));
    }

    if (shortcutKeyText.isNotEmpty())
    {
        g.setColour(kMenuDisabled);
        g.setFont(uiFont(10.5f));
        g.drawFittedText(shortcutKeyText, r.withTrimmedRight(12.0f).toNearestInt(),
                         juce::Justification::centredRight, 1, 0.8f);
    }
}

void VesperaLookAndFeel::drawPopupMenuSectionHeader(juce::Graphics& g,
                                                    const juce::Rectangle<int>& area,
                                                    const juce::String& sectionName)
{
    const juce::Rectangle<float> r = area.toFloat();
    g.setColour(kMenuBrass.withAlpha(0.90f));
    g.setFont(boldFont(10.5f).withExtraKerningFactor(0.08f));
    g.drawFittedText(sectionName.toUpperCase(), r.withTrimmedLeft(14.0f).toNearestInt(),
                     juce::Justification::centredLeft, 1, 0.86f);
    g.setColour(kMenuBrassDark.withAlpha(0.32f));
    g.fillRect(r.getX() + 14.0f, r.getBottom() - 2.0f,
               juce::jmax(0.0f, r.getWidth() - 28.0f), 0.7f);
}

juce::Font VesperaLookAndFeel::getPopupMenuFont()
{
    return uiFont(12.5f);
}

void VesperaLookAndFeel::getIdealPopupMenuItemSize(const juce::String& text,
                                                   bool isSeparator,
                                                   int standardMenuItemHeight,
                                                   int& idealWidth, int& idealHeight)
{
    if (isSeparator)
    {
        idealWidth = 120;
        idealHeight = 11;
        return;
    }
    const auto font = uiFont(12.5f);
    idealWidth = juce::jmax(190, juce::roundToInt(font.getStringWidthFloat(text)) + 68);
    idealHeight = juce::jmax(24, standardMenuItemHeight > 0 ? standardMenuItemHeight + 2 : 26);
}

juce::Font VesperaLookAndFeel::displayFont(float height)
{
    static const auto typeface =
        loadTypeface(BinaryData::EBGaramond12Bold_ttf, BinaryData::EBGaramond12Bold_ttfSize);
    return juce::Font(typeface).withHeight(height);
}

juce::Font VesperaLookAndFeel::uiFont(float height)
{
    static const auto typeface =
        loadTypeface(BinaryData::UISansRegular_ttf, BinaryData::UISansRegular_ttfSize);
    return juce::Font(typeface).withHeight(height);
}

juce::Font VesperaLookAndFeel::boldFont(float height)
{
    static const auto typeface =
        loadTypeface(BinaryData::UISansBold_ttf, BinaryData::UISansBold_ttfSize);
    return juce::Font(typeface).withHeight(height);
}

juce::Colour VesperaLookAndFeel::colourFromString(const juce::String& value, juce::Colour fallback)
{
    const auto text = value.trim();
    if (text.isEmpty())
        return fallback;
    if (text.startsWith("#") && text.length() == 7)
        return juce::Colour::fromString("FF" + text.substring(1));
    if (text.startsWith("#") && text.length() == 9)
        return juce::Colour::fromString(text.substring(1));
    return juce::Colour::fromString(text);
}

} // namespace vespera
