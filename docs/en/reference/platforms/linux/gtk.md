# Linux/Unix (GTK)

![Toga Demo running on Linux using GTK.](/images/toga-demo-gtk.png){ width="450" }

/// caption

///

The Toga backend for Linux (and other Unix-like operating systems) running the GNOME desktop environment is [`toga-gtk`](https://github.com/beeware/toga/tree/main/gtk).

/// admonition | GTK on Windows and macOS

Although GTK *can* be installed on Windows and macOS, and the `toga-gtk` backend *may* work on those platforms, this is not officially supported by Toga. We recommend using `toga-winforms` on [Windows][], and `toga-cocoa` on [macOS][].

///

[](){ #linux-prerequisites }

[](){ #gtk-prerequisites }

## Prerequisites { #gtk-prerequisites }

`toga-gtk` requires Python {{ min_python_version }}+, and GTK 3.22 or newer. It also requires `libgirepository 2.0`; older Linux distributions (including Debian 12 and Ubuntu 22.04) do not provide this library.

Most testing occurs with GTK 3.24 as this is the version that has shipped with Ubuntu 24.04.

The system packages that provide GTK must be installed manually:

-8<- "snippets/gtk-prerequisites.md"

## Installation

`toga-gtk` is installed automatically on any Linux machine (machines that report `sys.platform == 'linux'`), or any FreeBSD machine (machines that report `sys.platform == 'freebsd*'`). It can be manually installed by running:

```console
$ python -m pip install toga-gtk
```

### GTK 4 support (experimental)

Toga also has experimental support for GTK 4, which requires the use of GTK 4.10 or newer. This requirement is met by Debian 13, Ubuntu 24.04, and Fedora 41. Most testing occurs with GTK 4.14, as this is the version that ships with Ubuntu 24.04.

If you want to use the experimental GTK 4 backend, run:

```console
$ python -m pip install toga-gtk[gtk4]
```

and set the `TOGA_GTK` environment variable:

```console
$ export TOGA_GTK=4
```

The experimental GTK 4 backend also aims to provides support for integrating with desktop environment-specific libraries. At present, `libadwaita` is the only supported library of this kind. This functionality requires libadwaita 1.5 or newer. libadwaita integration is automatically enabled on GNOME desktops if GTK4 support is enabled, and automatically disabled on non-GNOME desktops when using GTK4. To explicitly enable integration with libadwaita, set:

```console
$ export TOGA_GTKLIB=Adw
```

To explicitly disable integration with libadwaita, set:

```console
$ export TOGA_GTKLIB=None
```

An unset or empty ``$TOGA_GTKLIB`` will trigger automatic detection.

Most testing occurs with libadwaita 1.5, as this is the version that ships with Ubuntu 24.04.

We have no immediate plans to integrate with tauOS's libhelium or elementaryOS's Granite, but we're open to contributions adding support for these libraries.

## Implementation details

The `toga-gtk` backend uses the [GTK3 API](https://docs.gtk.org/gtk3/). The experimental GTK 4 `toga-gtk` backend uses the [GTK4 API](https://docs.gtk.org/gtk4/).

The native APIs are accessed using the [PyGObject binding](https://pygobject.readthedocs.io).

## Platform-specific APIs

### App lifecycle hooks

GTK notifies an app of lifecycle events (such as startup, activation, windows being added or removed, and shutdown) by emitting signals on the native `Gtk.Application`. Toga connects each of these signals to a method on the GTK `App` implementation class that is prefixed with `gtk_`. For example, the `shutdown` signal is handled by `gtk_shutdown()` on the GTK App class.

An app can hook into a lifecycle event by defining a custom subclass of the GTK App implementation class, and registering it with [`toga.register_impl()`][toga.platform.register_impl]:

```python
import toga

if toga.backend == "toga_gtk":
    from toga_gtk.app import App as GTKApp

    @toga.register_impl("App")
    class MyGTKApp(GTKApp):
        def gtk_shutdown(self, data=None):
            # ... custom logic before default Toga implementation ...
            super().gtk_shutdown(data)
            # ... custom logic after default Toga implementation ...
```

See [Registering implementations at runtime][register-impl-at-runtime] for more details.

Each hook receives the same arguments as the underlying GTK signal handler. `gtk_startup()` starts the Toga app; if you override it, call the base implementation, as shown in the example above, or the app won't start.

## Reference

<!-- rumdl-disable MD013 MD022 MD023 -->
::: toga_gtk.app.App
    options:
        show_root_heading: false
        show_root_toc_entry: false
        members:
            - gtk_startup
            - gtk_activate
            - gtk_shutdown
            - gtk_window_added
            - gtk_window_removed
