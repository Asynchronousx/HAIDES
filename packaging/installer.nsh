; The third host's installer, the one line of its own (`nsis.include` in `packaging/systems.py`; the builder's templates
; insert the macro below once the app is in its place, before it is started).
; The builder's installer keeps a whole copy of itself in the person's folder, for an update that fetches the
; differences alone. This app never makes one, and the removal knows nothing of that copy: over 100 MB, for good. It is
; taken away at once, and so is its folder when nothing else is in it.
!macro customInstall
  Delete "$LOCALAPPDATA\${APP_INSTALLER_STORE_FILE}"                         ; the copy, by the builder's own name for it
  ${StdUtils.GetParentPath} $R5 "$LOCALAPPDATA\${APP_INSTALLER_STORE_FILE}"  ; its folder, as `copyFile` finds it
  RMDir "$R5"                                                                ; only when it is empty
!macroend
