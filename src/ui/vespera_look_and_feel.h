#pragma once

#include <juce_gui_basics/juce_gui_basics.h>

namespace vespera
{
class VesperaLookAndFeel : public juce::LookAndFeel_V4
{
public:
    VesperaLookAndFeel();

    void drawTooltip(juce::Graphics&, const juce::String& text, int width, int height) override;

    static juce::Font displayFont(float height);
    static juce::Font uiFont(float height);
    static juce::Font boldFont(float height);

    /** Safe hex parse: forces an opaque alpha channel. */
    static juce::Colour colourFromString(const juce::String& value, juce::Colour fallback);

    static const juce::Colour obsidian;
    static const juce::Colour walnut;
    static const juce::Colour brass;
    static const juce::Colour ivory;
    static const juce::Colour dim;
};
} // namespace vespera
