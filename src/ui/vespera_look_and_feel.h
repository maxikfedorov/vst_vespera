#pragma once

#include <juce_gui_basics/juce_gui_basics.h>

namespace vespera
{
class VesperaLookAndFeel : public juce::LookAndFeel_V4
{
public:
    VesperaLookAndFeel();

    void drawTooltip(juce::Graphics&, const juce::String& text, int width, int height) override;

    void drawPopupMenuBackground(juce::Graphics&, int width, int height) override;
    void drawPopupMenuItem(juce::Graphics&, const juce::Rectangle<int>& area,
                           bool isSeparator, bool isActive, bool isHighlighted, bool isTicked,
                           bool hasSubMenu, const juce::String& text,
                           const juce::String& shortcutKeyText, const juce::Drawable* icon,
                           const juce::Colour* textColour) override;
    void drawPopupMenuSectionHeader(juce::Graphics&, const juce::Rectangle<int>& area,
                                    const juce::String& sectionName) override;
    juce::Font getPopupMenuFont() override;
    void getIdealPopupMenuItemSize(const juce::String& text, bool isSeparator,
                                   int standardMenuItemHeight, int& idealWidth,
                                   int& idealHeight) override;

    static juce::PopupMenu::Options menuOptions(juce::Component* parent,
                                                juce::Component* target,
                                                int minimumWidth = 0);
    static void configureMenu(juce::PopupMenu& menu);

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
