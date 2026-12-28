import os
import subprocess
from pathlib import Path

from toga.constants import CENTER, JUSTIFY, LEFT, RIGHT

from . import Gtk
from .gtk import GTK_VERSION


def gtk_text_align(alignment):
    """Convert Toga text alignments into arguments compatible with Gtk."""
    return {
        LEFT: (0.0, Gtk.Justification.LEFT),
        RIGHT: (1.0, Gtk.Justification.RIGHT),
        CENTER: (0.5, Gtk.Justification.CENTER),
        JUSTIFY: (0.0, Gtk.Justification.FILL),
    }[alignment]


def check_webkit_sandbox(widget):  # pragma: no-cover-if-gtk3
    """Raise an error if WebKitGTK can't start its sandbox.

    WebKitGTK's 6.0 API aborts the app if it can't sandbox web content, so this must be
    called before creating a web view.
    """
    # WebKit won't abort if the sandbox has been turned off, or if it's running inside a
    # Flatpak, Snap, or Podman container.
    if (
        os.getenv("WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS", "0") != "0"
        or Path("/.flatpak-info").exists()
        or {"SNAP", "SNAP_NAME", "SNAP_REVISION"} <= os.environ.keys()
        or Path("/run/.containerenv").exists()
    ):
        return

    # Start bubblewrap with the namespaces that all of WebKit's sandboxed processes use.
    result = subprocess.run(
        [
            "bwrap",
            "--ro-bind",
            "/",
            "/",
            "--proc",
            "/proc",
            "--dev",
            "/dev",
            "--unshare-pid",
            "--unshare-uts",
            "true",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"WebKitGTK can't start its sandbox ({result.stderr.strip()}). On Ubuntu "
            "24.04, the app needs an AppArmor profile that allows user namespaces. See "
            f"https://toga.beeware.org/en/stable/reference/api/widgets/{widget}/"
            f"#{widget}-system-requires for details."
        )


if GTK_VERSION >= (4, 0, 0):  # pragma: no-cover-if-gtk3

    def create_toga_native(native_gtk_class):
        """Create a new native class from a native gtk class, whose virtual functions
        could be safely overridden."""
        toga_native_class = type(
            native_gtk_class.__gtype__.name,
            (native_gtk_class,),
            {"base_class": native_gtk_class},  # Store the base class type
        )
        return toga_native_class
