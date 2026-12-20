"""QGIS OSX Icon Fix plugin entry point."""


def classFactory(iface):
    """Instantiate the plugin for QGIS."""
    from .plugin import OsxIconFixPlugin

    return OsxIconFixPlugin(iface)
