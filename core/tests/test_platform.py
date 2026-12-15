import sys
import warnings
from importlib.metadata import EntryPoint
from types import ModuleType
from unittest.mock import Mock

import pytest

import toga
import toga.platform
from toga.platform import (
    Factory,
    current_platform,
    get_backend,
    get_current_platform,
    get_factory,
)
from toga_dummy.app import App


@pytest.fixture
def clean_env(monkeypatch):
    monkeypatch.delenv("TOGA_BACKEND")


def patch_platforms(monkeypatch, platforms):
    """Install mock backends.

    Each platform is a `(name, is_current)` tuple. A backend module named
    `<name>_module` is registered in the `toga.backends` group, and provides an `App`
    implementation via the `toga_core.backend.<name>_module` group.
    """
    backend_group = "toga.backends"
    entry_points = []
    for name, is_current in platforms:
        module_name = f"{name}_module"
        module = ModuleType(module_name)
        module.App = type(f"{name}_App", (), {})
        monkeypatch.setitem(sys.modules, module_name, module)

        entry_points.extend(
            [
                EntryPoint(
                    name=current_platform if is_current else name,
                    value=module_name,
                    group=backend_group,
                ),
                EntryPoint(
                    name="App",
                    value=f"{module_name}:App",
                    group=f"toga_core.backend.{module_name}",
                ),
            ]
        )

    def mock_entry_points(group):
        return [
            entry_point for entry_point in entry_points if entry_point.group == group
        ]

    monkeypatch.setattr(
        toga.platform,
        "entry_points",
        mock_entry_points,
    )


def install_interface_distribution(monkeypatch, tmp_path, interface, maintainer):
    """Install the metadata of a package that provides implementations of an
    interface, as importlib.metadata would see it after a pip install."""
    dist_info = tmp_path / f"{interface}-1.0.dist-info"
    dist_info.mkdir()
    (dist_info / "METADATA").write_text(
        "Metadata-Version: 2.1\n"
        f"Name: {interface}\n"
        "Version: 1.0\n"
        f"Maintainer-email: {maintainer}\n",
        encoding="utf-8",
    )
    # The implementation is for a backend other than the one in use; whether an
    # interface is official is a property of the package, not of the backend.
    (dist_info / "entry_points.txt").write_text(
        f"[{interface}.backend.toga_other]\nWidget = {interface}:Widget\n",
        encoding="utf-8",
    )
    monkeypatch.syspath_prepend(tmp_path)


def test_get_current_platform_desktop():
    assert (
        get_current_platform()
        == {
            "darwin": "macOS",
            "linux": "linux",
            "win32": "windows",
        }[sys.platform]
    )


def test_get_current_platform_android_inferred(monkeypatch):
    """Android platform can be inferred from existence of sys.getandroidapilevel."""
    monkeypatch.setattr(sys, "platform", "linux")
    try:
        # since there isn't an existing attribute of this name, it can't be patched.
        sys.getandroidapilevel = Mock(return_value=42)
        assert get_current_platform() == "android"
    finally:
        del sys.getandroidapilevel


def test_get_current_platform_android(monkeypatch):
    """Android platform can be obtained directly from sys.platform."""
    monkeypatch.setattr(sys, "platform", "android")
    try:
        # since there isn't an existing attribute of this name, it can't be patched.
        sys.getandroidapilevel = Mock(return_value=42)
        assert get_current_platform() == "android"
    finally:
        del sys.getandroidapilevel


def test_get_current_platform_iOS(monkeypatch):
    """IOS platform can be obtained directly from sys.platform."""
    monkeypatch.setattr(sys, "platform", "ios")
    assert get_current_platform() == "iOS"


def test_get_current_platform_web(monkeypatch):
    """Web platform can be obtained directly from sys.platform."""
    monkeypatch.setattr(sys, "platform", "emscripten")
    assert get_current_platform() == "web"


@pytest.mark.parametrize("value", ["freebsd12", "freebsd13", "freebsd14"])
def test_get_current_platform_freebsd(monkeypatch, value):
    """FreeBSD platform can be obtained directly from sys.platform."""
    monkeypatch.setattr(sys, "platform", value)
    assert get_current_platform() == "freeBSD"


def _get_backend():
    get_backend.cache_clear()
    if hasattr(toga.platform, "backend"):
        del toga.platform.backend
    backend = get_backend()
    get_backend.cache_clear()
    if hasattr(toga.platform, "backend"):
        del toga.platform.backend
    return backend


def _get_factory():
    get_factory.cache_clear()
    get_backend.cache_clear()
    if hasattr(toga.platform, "backend"):
        del toga.platform.backend
    try:
        return get_factory()
    finally:
        get_factory.cache_clear()
        get_backend.cache_clear()
        if hasattr(toga.platform, "backend"):
            del toga.platform.backend


def _import_backend():
    get_backend.cache_clear()
    if hasattr(toga.platform, "backend"):
        del toga.platform.backend
    try:
        from toga.platform import backend

        return backend
    finally:
        if hasattr(toga.platform, "backend"):
            del toga.platform.backend
        get_backend.cache_clear()


def test_no_platforms(monkeypatch, clean_env):
    """Test we get errors when no platforms available."""
    patch_platforms(monkeypatch, [])

    with pytest.raises(
        RuntimeError,
        match=r"No Toga backend could be found.",
    ):
        _get_factory()

    with pytest.raises(
        RuntimeError,
        match=r"No Toga backend could be found.",
    ):
        _get_backend()

    with pytest.raises(
        RuntimeError,
        match=r"No Toga backend could be found.",
    ):
        _import_backend()


def test_one_platform_installed(monkeypatch, clean_env):
    """Test we find backend when one platform available."""
    patch_platforms(monkeypatch, [("only_platform", False)])

    factory = _get_factory()
    assert isinstance(factory, Factory)
    assert factory.group == "toga_core.backend.only_platform_module"
    assert factory.App is sys.modules["only_platform_module"].App

    backend = _get_backend()
    assert backend == "only_platform_module"

    backend = _import_backend()
    assert backend == "only_platform_module"


def test_multiple_platforms_installed(monkeypatch, clean_env):
    """Test we find backend when multiple platforms installed."""
    patch_platforms(
        monkeypatch,
        [
            ("other_platform", False),
            ("current_platform", True),
        ],
    )

    factory = _get_factory()
    assert isinstance(factory, Factory)
    assert factory.group == "toga_core.backend.current_platform_module"
    assert factory.App is sys.modules["current_platform_module"].App

    backend = _get_backend()
    assert backend == "current_platform_module"

    backend = _import_backend()
    assert backend == "current_platform_module"


def test_multiple_platforms_installed_fail_both_appropriate(monkeypatch, clean_env):
    """Test we error backend when multiple platforms appropriate platforms installed."""
    patch_platforms(
        monkeypatch,
        [
            ("current_platform_1", True),
            ("current_platform_2", True),
        ],
    )

    with pytest.raises(
        RuntimeError,
        match=(
            r"Multiple candidate toga backends found: \('current_platform_1_module' "
            r"\(.*\), 'current_platform_2_module' \(.*\)\). Uninstall the backends you "
            r"don't require, or use TOGA_BACKEND to specify a backend."
        ),
    ):
        _get_factory()

    with pytest.raises(
        RuntimeError,
        match=(
            r"Multiple candidate toga backends found: \('current_platform_1_module' "
            r"\(.*\), 'current_platform_2_module' \(.*\)\). Uninstall the backends you "
            r"don't require, or use TOGA_BACKEND to specify a backend."
        ),
    ):
        _get_backend()

    with pytest.raises(
        RuntimeError,
        match=(
            r"Multiple candidate toga backends found: \('current_platform_1_module' "
            r"\(.*\), 'current_platform_2_module' \(.*\)\). Uninstall the backends you "
            r"don't require, or use TOGA_BACKEND to specify a backend."
        ),
    ):
        _import_backend()


def test_multiple_platforms_installed_fail_none_appropriate(monkeypatch, clean_env):
    """Test we error backend when multiple platforms installed but inappropriate."""
    patch_platforms(
        monkeypatch,
        [
            ("other_platform_1", False),
            ("other_platform_2", False),
        ],
    )

    with pytest.raises(
        RuntimeError,
        match=(
            r"Multiple Toga backends are installed \('other_platform_1_module' "
            r"\(.*\), 'other_platform_2_module' \(.*\)\), but none of them match "
            r"your current platform \('.*'\). Install a backend for your current "
            r"platform, or use TOGA_BACKEND to specify a backend."
        ),
    ):
        _get_factory()

    with pytest.raises(
        RuntimeError,
        match=(
            r"Multiple Toga backends are installed \('other_platform_1_module' "
            r"\(.*\), 'other_platform_2_module' \(.*\)\), but none of them match "
            r"your current platform \('.*'\). Install a backend for your current "
            r"platform, or use TOGA_BACKEND to specify a backend."
        ),
    ):
        _get_backend()

    with pytest.raises(
        RuntimeError,
        match=(
            r"Multiple Toga backends are installed \('other_platform_1_module' "
            r"\(.*\), 'other_platform_2_module' \(.*\)\), but none of them match "
            r"your current platform \('.*'\). Install a backend for your current "
            r"platform, or use TOGA_BACKEND to specify a backend."
        ),
    ):
        _import_backend()


def test_environment_variable(monkeypatch):
    """Test environment variable works for toga backend."""
    monkeypatch.setenv("TOGA_BACKEND", "toga_dummy")
    try:
        factory = _get_factory()
        assert isinstance(factory, Factory)
        assert factory.interface == "toga_core"
        assert factory.group == "toga_core.backend.toga_dummy"
        assert factory.App is App

        backend = _get_backend()
        assert backend == "toga_dummy"

        backend = _import_backend()
        assert backend == "toga_dummy"
    finally:
        monkeypatch.delenv("TOGA_BACKEND")


def test_environment_variable_fail(monkeypatch, clean_env):
    """Test environment variable fails if no matching backend."""
    monkeypatch.setenv("TOGA_BACKEND", "fake_platform_module")
    try:
        with pytest.raises(
            RuntimeError,
            match=r"Backend 'fake_platform_module' doesn't define any "
            r"'toga_core\.backend\.fake_platform_module' entry points\. "
            r"Backends must register their implementations using entry points; "
            r"factory modules are no longer supported\. Valid backends are: ",
        ):
            _get_factory()

        backend = _get_backend()
        assert backend == "fake_platform_module"

        backend = _import_backend()
        assert backend == "fake_platform_module"
    finally:
        monkeypatch.delenv("TOGA_BACKEND")


def test_factory_class():
    """Test default factory class creation."""
    factory = Factory()

    assert factory.interface == "toga_core"
    assert factory.backend == "toga_dummy"
    assert factory.group == "toga_core.backend.toga_dummy"


def test_factory_class_interface():
    """Test custom factory class creation."""
    factory = Factory("togax_dummy")

    assert factory.interface == "togax_dummy"
    assert factory.backend == "toga_dummy"
    assert factory.group == "togax_dummy.backend.toga_dummy"


def test_factory_class_explicit_core_interface():
    """Requesting Toga's own interface by name doesn't warn."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        factory = Factory("toga_core")

    assert factory.interface == "toga_core"
    assert factory.group == "toga_core.backend.toga_dummy"


def test_factor_class_warns_toga():
    """Test custom factory class creation with toga_* namespace."""
    with pytest.warns(
        RuntimeWarning,
        match=(
            r"Unrecognized official Toga interface 'toga_nonexistent'\. "
            r"Third party interface names should start with 'togax_'"
        ),
    ):
        Factory("toga_nonexistent")


def test_factor_class_warns_togax():
    """Test custom factory class creation not in togax_* namespace."""
    with pytest.warns(
        RuntimeWarning,
        match=r"Third party interface names should start with 'togax_'",
    ):
        Factory("foo_test")


def test_factory_class_official_interface(monkeypatch, tmp_path):
    """A toga_* interface provided by a BeeWare-maintained package doesn't warn."""
    install_interface_distribution(
        monkeypatch, tmp_path, "toga_official", "BeeWare Team <team@beeware.org>"
    )

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        factory = Factory("toga_official")

    assert factory.interface == "toga_official"
    assert factory.group == "toga_official.backend.toga_dummy"


def test_factory_class_warns_unofficial_interface(monkeypatch, tmp_path):
    """A toga_* interface provided by a third-party package warns."""
    install_interface_distribution(
        monkeypatch, tmp_path, "toga_unofficial", "Someone Else <someone@example.com>"
    )

    with pytest.warns(
        RuntimeWarning,
        match=(
            r"Unrecognized official Toga interface 'toga_unofficial'\. "
            r"Third party interface names should start with 'togax_'"
        ),
    ):
        Factory("toga_unofficial")


@pytest.fixture
def clean_factory():
    """Ensure that registrations made by a test don't leak into other tests."""
    get_factory.cache_clear()
    yield
    get_factory.cache_clear()


def test_get_factory_same_instance(clean_factory):
    """Every way of requesting the core interface returns the same factory."""
    factory = get_factory()

    assert get_factory(None) is factory
    assert get_factory(interface=None) is factory
    assert get_factory("toga_core") is factory
    assert get_factory("togax_dummy") is not factory


async def test_register_impl_app(clean_factory, monkeypatch, tmp_path):
    """A registered App implementation is used without overriding create()."""
    monkeypatch.setenv("TOGA_DUMMY_HOME", str(tmp_path / "toga-dummy"))

    @toga.register_impl("App")
    class CustomApp(App):
        def beep(self):
            self.custom_beep = True

    class MyApp(toga.App):
        def startup(self):
            self.main_window = toga.MainWindow()

    app = MyApp(formal_name="Test App", app_id="org.beeware.toga.test-app")

    assert type(app._impl) is CustomApp

    app.beep()
    assert hasattr(app._impl, "custom_beep")


def test_register_impl_returns_class(clean_factory):
    """The decorator returns the class unmodified."""

    class Custom:
        pass

    assert toga.register_impl("App")(Custom) is Custom


def test_register_impl_unimplemented(clean_factory):
    """A class can be registered for a name the backend doesn't implement."""
    factory = get_factory()
    with pytest.raises(NotImplementedError):
        _ = factory.NotAWidget

    @toga.register_impl("NotAWidget")
    class NotAWidget:
        pass

    assert factory.NotAWidget is NotAWidget


def test_register_impl_twice(clean_factory):
    """If a name is registered twice, the last registration is used."""

    @toga.register_impl("App")
    class First(App):
        pass

    with pytest.warns(
        RuntimeWarning,
        match=(
            r"'App' has already been registered for the toga_core interface as "
            r".*First\. .*Second will be used instead\."
        ),
    ):

        @toga.register_impl("App")
        class Second(App):
            pass

    assert get_factory().App is Second


def test_register_impl_after_load(clean_factory):
    """Registering a name that has already been loaded warns, but is used."""
    factory = get_factory()
    assert factory.App is App

    with pytest.warns(
        RuntimeWarning,
        match=(
            r".*Late was registered for 'App' after the original implementation "
            r"\(App\) had already been loaded\. Objects that have already been "
            r"created will continue to use App; only new objects will use .*Late\."
        ),
    ):

        @toga.register_impl("App")
        class Late(App):
            pass

    assert factory.App is Late


def test_register_impl_explicit_core_interface(clean_factory):
    """Naming the toga_core interface explicitly registers with the default factory."""

    @toga.register_impl("NotAWidget", interface="toga_core")
    class NotAWidget:
        pass

    assert get_factory().NotAWidget is NotAWidget


def test_register_impl_interface(clean_factory):
    """A registration only affects the factory for its interface."""

    @toga.register_impl("CustomThing", interface="togax_dummy")
    class CustomThing:
        pass

    assert get_factory("togax_dummy").CustomThing is CustomThing
    with pytest.raises(NotImplementedError):
        _ = get_factory().CustomThing
