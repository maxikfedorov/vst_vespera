#include "plugin_editor.h"

#include "plugin_processor.h"

#include <cmath>

namespace vespera
{
VesperaAudioProcessorEditor::VesperaAudioProcessorEditor(VesperaAudioProcessor& processor)
    : juce::AudioProcessorEditor(processor)
{
    setName("VESPERA");
    setOpaque(true);
    setLookAndFeel(&lookAndFeel_);
    setConstrainer(nullptr);
    setResizable(false, false);
    setSize(960, 720);
    jassert(! isResizable());
}

VesperaAudioProcessorEditor::~VesperaAudioProcessorEditor()
{
    setLookAndFeel(nullptr);
}

void VesperaAudioProcessorEditor::paint(juce::Graphics& g)
{
    const auto bounds = getLocalBounds().toFloat();
    const float w = bounds.getWidth();
    const float h = bounds.getHeight();

    // Obsidian background with a subtle walnut vertical gradient in the lower field.
    g.setGradientFill(juce::ColourGradient(
        VesperaLookAndFeel::obsidian, 0.0f, 0.0f,
        juce::Colour(0xFF1B1512), 0.0f, h, false));
    g.fillRect(bounds);

    // Top System Bar: 960 x 48, #151311 (VESPERA standard).
    const juce::Rectangle<float> topBar(0.0f, 0.0f, w, 48.0f);
    g.setColour(juce::Colour(0xFF151311));
    g.fillRect(topBar);
    g.setColour(VesperaLookAndFeel::brass.withAlpha(0.55f));
    g.fillRect(0.0f, 47.0f, w, 1.0f);

    // Brand logo in EB Garamond Bold.
    g.setColour(VesperaLookAndFeel::ivory);
    g.setFont(VesperaLookAndFeel::displayFont(29.0f));
    g.drawText("VESPERA", juce::Rectangle<float>(24.0f, 7.0f, 190.0f, 34.0f),
               juce::Justification::centredLeft, false);

    g.setColour(VesperaLookAndFeel::brass);
    g.setFont(VesperaLookAndFeel::uiFont(12.0f));
    g.drawText(juce::String::fromUTF8("Luthier Resonator \xC2\xB7 FEDOROV"),
               juce::Rectangle<float>(190.0f, 10.0f, 360.0f, 28.0f),
               juce::Justification::centredLeft, false);

    const juce::String status =
        juce::String::fromUTF8("v0.2.0 \xC2\xB7 48 APVTS \xC2\xB7 Stereo SSE2");
    g.setFont(VesperaLookAndFeel::boldFont(11.5f));
    g.setColour(VesperaLookAndFeel::ivory.withAlpha(0.88f));
    g.drawText(status, juce::Rectangle<float>(w - 360.0f, 10.0f, 336.0f, 28.0f),
               juce::Justification::centredRight, false);

    // Walnut faceplate panel with brass hairline frame.
    const juce::Rectangle<float> panel(36.0f, 78.0f, w - 72.0f, h - 116.0f);
    g.setColour(VesperaLookAndFeel::walnut);
    g.fillRoundedRectangle(panel, 14.0f);
    g.setColour(VesperaLookAndFeel::brass.withAlpha(0.65f));
    g.drawRoundedRectangle(panel.reduced(0.75f), 14.0f, 1.5f);
    g.setColour(VesperaLookAndFeel::brass.withAlpha(0.22f));
    g.drawRoundedRectangle(panel.reduced(9.0f), 10.0f, 1.0f);

    // Hero title and subtitle in FEDOROV brand fonts.
    g.setColour(VesperaLookAndFeel::ivory);
    g.setFont(VesperaLookAndFeel::displayFont(76.0f));
    g.drawText("VESPERA", juce::Rectangle<float>(0.0f, 140.0f, w, 96.0f),
               juce::Justification::centred, false);

    g.setColour(VesperaLookAndFeel::brass);
    g.setFont(VesperaLookAndFeel::uiFont(19.0f));
    g.drawText(juce::String::fromUTF8("Luthier Resonator \xE2\x80\x94 ML Sympathetic Harp & Bright Stretch Reverb"),
               juce::Rectangle<float>(0.0f, 238.0f, w, 34.0f),
               juce::Justification::centred, false);

    // Six placeholder knob wells (3 + 3) with brass rings and ivory tick marks.
    const char* leftLabels[] = {"WARMTH", "CHAMBER", "STRINGS"};
    const char* rightLabels[] = {"STRETCH", "SHEEN", "PEDAL"};
    const float cx[6] = {190.0f, 330.0f, 470.0f, 640.0f, 730.0f, 820.0f};
    const float cy[6] = {430.0f, 430.0f, 430.0f, 430.0f, 430.0f, 430.0f};
    for (int i = 0; i < 6; ++i)
    {
        const float radius = 40.0f;
        g.setColour(juce::Colour(0xFF120E0B));
        g.fillEllipse(cx[i] - radius, cy[i] - radius, radius * 2.0f, radius * 2.0f);
        g.setColour(VesperaLookAndFeel::brass.withAlpha(0.85f));
        g.drawEllipse(cx[i] - radius, cy[i] - radius, radius * 2.0f, radius * 2.0f, 2.0f);
        g.setColour(VesperaLookAndFeel::brass.withAlpha(0.30f));
        g.drawEllipse(cx[i] - radius * 0.72f, cy[i] - radius * 0.72f,
                      radius * 1.44f, radius * 1.44f, 1.0f);
        g.setColour(VesperaLookAndFeel::ivory);
        g.drawLine(cx[i], cy[i], cx[i], cy[i] - radius * 0.72f, 2.0f);
        g.setFont(VesperaLookAndFeel::boldFont(11.5f));
        const char* label = i < 3 ? leftLabels[i] : rightLabels[i - 3];
        g.drawText(label, juce::Rectangle<float>(cx[i] - 56.0f, cy[i] + 48.0f, 112.0f, 20.0f),
                   juce::Justification::centred, false);
    }

    // Pole captions and footer build metadata.
    g.setColour(VesperaLookAndFeel::brass.withAlpha(0.75f));
    g.setFont(VesperaLookAndFeel::boldFont(12.5f));
    g.drawText("CHAMBER POLE", juce::Rectangle<float>(110.0f, 520.0f, 360.0f, 22.0f),
               juce::Justification::centred, false);
    g.drawText("AETHER POLE", juce::Rectangle<float>(610.0f, 520.0f, 260.0f, 22.0f),
               juce::Justification::centred, false);

    g.setColour(VesperaLookAndFeel::ivory.withAlpha(0.78f));
    g.setFont(VesperaLookAndFeel::uiFont(12.0f));
    g.drawText(juce::String::fromUTF8("Iteration 1B \xC2\xB7 C++20 / JUCE 7.0.12 \xC2\xB7 SSE2"),
               juce::Rectangle<float>(0.0f, 588.0f, w, 24.0f),
               juce::Justification::centred, false);
    g.setColour(VesperaLookAndFeel::brass.withAlpha(0.5f));
    g.fillRect(160.0f, 620.0f, w - 320.0f, 1.0f);
    g.setColour(VesperaLookAndFeel::ivory.withAlpha(0.55f));
    g.setFont(VesperaLookAndFeel::uiFont(11.0f));
    g.drawText("48 APVTS parameters frozen \xC2\xB7 0 ms hard-bypass contract",
               juce::Rectangle<float>(0.0f, 634.0f, w, 22.0f),
               juce::Justification::centred, false);
}

} // namespace vespera
