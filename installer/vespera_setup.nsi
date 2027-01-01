; VESPERA by FEDOROV — Windows x64 NSIS installer (v1.1.0)
; Build: makensis -DROOT=<repo-root> -DOUTFILE=<setup.exe> installer/vespera_setup.nsi

!include "MUI2.nsh"
!include "LogicLib.nsh"

!ifndef ROOT
  !define ROOT ".."
!endif
!ifndef OUTFILE
  !define OUTFILE "../dist/VESPERA_v1.1.0_Win64_Setup.exe"
!endif
!ifndef BUILD_DIR
  !define BUILD_DIR "${ROOT}/build_win"
!endif

!define APP_NAME "VESPERA"
!define APP_VERSION "1.1.0"
!define APP_PUBLISHER "FEDOROV"
!define APP_EXE "Vespera.exe"
!define VST3_BUNDLE "Vespera.vst3"
!define VST3_TARGET "$PROGRAMFILES64\Common Files\VST3\${VST3_BUNDLE}"
!define VST3_LEGACY_USER "$LOCALAPPDATA\Programs\Common\VST3\${VST3_BUNDLE}"
!define APP_INSTALL_DIR "$PROGRAMFILES64\FEDOROV\VESPERA"
!define APP_REG_KEY "Software\FEDOROV\VESPERA"
!define UNINST_REG_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\VESPERA"

Name "${APP_NAME} ${APP_VERSION}"
OutFile "${OUTFILE}"
InstallDir "${APP_INSTALL_DIR}"
InstallDirRegKey HKLM "${APP_REG_KEY}" "InstallDir"
RequestExecutionLevel admin
Unicode True
SetCompressor /SOLID lzma
ShowInstDetails show
ShowUninstDetails show

VIProductVersion "1.1.0.0"
VIAddVersionKey /LANG=1033 "ProductName" "${APP_NAME}"
VIAddVersionKey /LANG=1033 "ProductVersion" "${APP_VERSION}"
VIAddVersionKey /LANG=1033 "FileVersion" "1.1.0.0"
VIAddVersionKey /LANG=1033 "CompanyName" "${APP_PUBLISHER}"
VIAddVersionKey /LANG=1033 "FileDescription" "VESPERA by FEDOROV Installer"
VIAddVersionKey /LANG=1033 "LegalCopyright" "Copyright (C) FEDOROV - GNU GPLv3"

!define MUI_ICON "${ROOT}/assets/vespera.ico"
!define MUI_UNICON "${ROOT}/assets/vespera.ico"
!define MUI_ABORTWARNING

; Branding artwork: 24-bit uncompressed RGB BMPs (no alpha channel).
!define MUI_WELCOMEFINISHPAGE_BITMAP "${ROOT}/installer/vespera_wizard_164x314.bmp"
!define MUI_UNWELCOMEFINISHPAGE_BITMAP "${ROOT}/installer/vespera_wizard_164x314.bmp"
!define MUI_HEADERIMAGE
!define MUI_HEADERIMAGE_RIGHT
!define MUI_HEADERIMAGE_BITMAP "${ROOT}/installer/vespera_header_150x57.bmp"
!define MUI_HEADERIMAGE_UNBITMAP "${ROOT}/installer/vespera_header_150x57.bmp"

!define MUI_WELCOMEPAGE_TITLE "Welcome to VESPERA ${APP_VERSION}"
!define MUI_WELCOMEPAGE_TEXT "Luthier Resonator, Embedded ML Sympathetic Harp and Bright Stretch Reverb for Baritone and Guitar.$\r$\n$\r$\nThis assistant installs the 64-bit VST3 plugin and the Standalone application on Windows x64.$\r$\n$\r$\nClick Next to continue."
!define MUI_FINISHPAGE_TITLE "VESPERA ${APP_VERSION} is ready"
!define MUI_FINISHPAGE_TEXT "VESPERA has been installed on your computer.$\r$\n$\r$\nThe VST3 plugin is available to your 64-bit host, and the Standalone application is ready from the Start Menu.$\r$\n$\r$\nClick Finish to close this wizard."

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "${ROOT}/LICENSE"
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "English"

Function .onInit
  SetRegView 64
FunctionEnd

Function un.onInit
  SetRegView 64
FunctionEnd

; ---------------------------------------------------------------------------
; Always-installed core: uninstaller, registry metadata, legacy duplicate cleanup.
; ---------------------------------------------------------------------------
Section "-Core" SEC_CORE
  SetOutPath "$INSTDIR"
  WriteUninstaller "$INSTDIR\Uninstall.exe"

  ; Remove stale per-user duplicate that Ableton Live would otherwise prefer.
  RMDir /r "${VST3_LEGACY_USER}"

  WriteRegStr HKLM "${APP_REG_KEY}" "InstallDir" "$INSTDIR"
  WriteRegStr HKLM "${APP_REG_KEY}" "Version" "${APP_VERSION}"
  WriteRegStr HKLM "${UNINST_REG_KEY}" "DisplayName" "${APP_NAME} ${APP_VERSION}"
  WriteRegStr HKLM "${UNINST_REG_KEY}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKLM "${UNINST_REG_KEY}" "Publisher" "${APP_PUBLISHER}"
  WriteRegStr HKLM "${UNINST_REG_KEY}" "DisplayIcon" "$INSTDIR\${APP_EXE},0"
  WriteRegStr HKLM "${UNINST_REG_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKLM "${UNINST_REG_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKLM "${UNINST_REG_KEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKLM "${UNINST_REG_KEY}" "NoModify" 1
  WriteRegDWORD HKLM "${UNINST_REG_KEY}" "NoRepair" 1
SectionEnd

; ---------------------------------------------------------------------------
; VST3 plugin bundle (x86_64-win) -> machine-wide Common Files\VST3
; ---------------------------------------------------------------------------
Section "VST3 Plugin (64-bit)" SEC_VST3
  SetOutPath "${VST3_TARGET}"
  File /r "${BUILD_DIR}/Vespera_artefacts/Release/VST3/${VST3_BUNDLE}/*.*"
  WriteRegStr HKLM "${APP_REG_KEY}" "VST3Dir" "${VST3_TARGET}"
  WriteRegStr HKLM "${UNINST_REG_KEY}" "VST3Dir" "${VST3_TARGET}"
SectionEnd

; ---------------------------------------------------------------------------
; Standalone application + Start Menu shortcut
; ---------------------------------------------------------------------------
Section "Standalone Application" SEC_STANDALONE
  SetOutPath "$INSTDIR"
  File "${BUILD_DIR}/Vespera_artefacts/Release/Standalone/${APP_EXE}"
  File "${ROOT}/LICENSE"
  SetOutPath "$INSTDIR"
  CreateDirectory "$SMPROGRAMS\FEDOROV"
  CreateShortcut "$SMPROGRAMS\FEDOROV\VESPERA.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0
  CreateShortcut "$SMPROGRAMS\FEDOROV\Uninstall VESPERA.lnk" "$INSTDIR\Uninstall.exe"
  WriteRegStr HKLM "${APP_REG_KEY}" "StandaloneDir" "$INSTDIR"
  WriteRegStr HKLM "${UNINST_REG_KEY}" "StandaloneDir" "$INSTDIR"
SectionEnd

; ---------------------------------------------------------------------------
; Optional desktop shortcut
; ---------------------------------------------------------------------------
Section /o "Desktop Shortcut" SEC_DESKTOP
  CreateShortcut "$DESKTOP\VESPERA.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0
SectionEnd

LangString DESC_SEC_VST3 ${LANG_ENGLISH} "Install the VESPERA VST3 plugin (64-bit) to C:\Program Files\Common Files\VST3\Vespera.vst3."
LangString DESC_SEC_STANDALONE ${LANG_ENGLISH} "Install the VESPERA Standalone application and Start Menu shortcuts."
LangString DESC_SEC_DESKTOP ${LANG_ENGLISH} "Create a VESPERA shortcut on the Desktop."

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_VST3} $(DESC_SEC_VST3)
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_STANDALONE} $(DESC_SEC_STANDALONE)
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_DESKTOP} $(DESC_SEC_DESKTOP)
!insertmacro MUI_FUNCTION_DESCRIPTION_END

; ---------------------------------------------------------------------------
; Uninstaller
; ---------------------------------------------------------------------------
Section "Uninstall"
  SetRegView 64
  RMDir /r "${VST3_TARGET}"
  RMDir /r "$INSTDIR"
  Delete "$SMPROGRAMS\FEDOROV\VESPERA.lnk"
  Delete "$SMPROGRAMS\FEDOROV\Uninstall VESPERA.lnk"
  RMDir "$SMPROGRAMS\FEDOROV"
  Delete "$DESKTOP\VESPERA.lnk"
  DeleteRegKey HKLM "${UNINST_REG_KEY}"
  DeleteRegKey HKLM "${APP_REG_KEY}"
  RMDir "$PROGRAMFILES64\FEDOROV"
SectionEnd
