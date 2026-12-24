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
} // namespace

VesperaLookAndFeel::VesperaLookAndFeel()
{
    setColour(juce::ResizableWindow::backgroundColourId, obsidian);
    setColour(juce::Label::textColourId, ivory);
    setColour(juce::TextButton::textColourOffId, ivory);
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
