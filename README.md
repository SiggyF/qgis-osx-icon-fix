# qgis-osx-icon-fix

QGIS plugin workaround for missing menu icons on macOS ([qgis/QGIS#64829](https://github.com/qgis/QGIS/issues/64829)).

> Note: This plugin was created with the use of Gemini.

## Why is this needed?

Starting in **Qt 6.7.3**, Qt changed its macOS platform behavior to align with Apple's Human Interface Guidelines (where native macOS application menus typically omit icons). Specifically, `Qt.ApplicationAttribute.AA_DontShowIconsInMenus` now defaults to `True` on macOS, and newly constructed `QAction` instances default to `isIconVisibleInMenu() == False`.

Although QGIS explicitly sets `QCoreApplication::setAttribute(Qt::AA_DontShowIconsInMenus, false)` in `src/app/main.cpp`, menu icons still fail to appear in Qt 6 macOS builds (such as **QGIS 4.x**):

- Actions created before `AA_DontShowIconsInMenus` is cleared—or actions whose `iconVisibleInMenu` property is not explicitly enabled—continue to report `isIconVisibleInMenu() == False`.
- Plugins and dynamic menus (such as *Open Recent*, context menus, or Processing menus) populate `QAction`s after startup or on-demand when a menu opens.

### Why Qt < 6 is not affected

On **Qt 5** (used by standard **QGIS 3.x** builds), `AA_DontShowIconsInMenus` defaults to `False` on macOS, so menu icons are already visible without any workaround.

If this plugin is enabled on Qt < 6 (`QT_VERSION < 0x060000`), it skips modifying any actions and displays an informational message in the QGIS message bar and log explaining that the workaround is only needed on Qt 6+.

## What the plugin does

When enabled on macOS (`sys.platform == "darwin"`) running **Qt 6+**:

1. Sets `QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_DontShowIconsInMenus, False)`.
2. Enables `action.setIconVisibleInMenu(True)` on all existing `QAction`s under `iface.mainWindow()`, `QApplication.instance()`, and all `topLevelWidgets()`—both at plugin load (`initGui`) and again once QGIS finishes loading all plugins (`iface.initializationCompleted`).
3. Installs a `QApplication` event filter listening for `QEvent.Type.ActionAdded` (`QActionEvent`) and `QMenu` `QEvent.Type.Show` events so dynamically populated menus and late-loaded plugins also display their icons.

## Installation

### Option 1: Install from ZIP in QGIS

Create a plugin ZIP containing the `qgis_osx_icon_fix/` directory:

```sh
zip -r qgis_osx_icon_fix.zip qgis_osx_icon_fix
```

Then in QGIS: **Plugins -> Manage and Install Plugins... -> Install from ZIP**, select `qgis_osx_icon_fix.zip`, and enable **OSX Icon Fix**.

### Option 2: Symlink for local development

Symlink `qgis_osx_icon_fix` into your QGIS profile's `python/plugins` directory (for example, `default` profile on macOS):

```sh
mkdir -p ~/Library/Application\ Support/QGIS/QGIS4/profiles/default/python/plugins
ln -s "$(pwd)/qgis_osx_icon_fix" ~/Library/Application\ Support/QGIS/QGIS4/profiles/default/python/plugins/qgis_osx_icon_fix
```

Restart QGIS and enable **OSX Icon Fix** in **Plugins -> Manage and Install Plugins...**.

## Testing

Run the unit tests using QGIS's bundled Python:

```sh
/Applications/QGIS-final-4_4_0.app/Contents/MacOS/python -m unittest discover -s tests -v
```
