# Windows

![Toga Demo running on Windows.](/images/toga-demo-winforms.png){ width="450" }

/// caption

///

The Toga backend for Windows is [`toga-winforms`](https://github.com/beeware/toga/tree/main/winforms).

## Prerequisites { #windows-prerequisites }

`toga-winforms` requires Windows 10 (Version 1703, build 15063) or newer, or Windows Server 2016 or newer, with either .NET Framework 4.x or .NET Core 10.

If you're on an x86-64 machine, .NET Framework 4.x is installed by default on Windows 10 and 11. Toga will use .NET Core 10 if it is installed. If you explicitly *want* to use .NET Framework 4.x, set the `TOGA_WINFORMS_USE_NETFX` environment variable to "1".

If you're using an ARM64 machine, and you're using a native ARM64 Python interpreter, you *must* use .NET Core 10. The [.NET Desktop Runtime can be downloaded from the .NET website](https://dotnet.microsoft.com/en-us/download/dotnet/10.0). If you're using an x86-64 interpreter on an ARM64 machine, Toga can use the .NET Framework install that is provided by default.

Toga uses the [Python.NET](https://pythonnet.github.io) library to access the underlying WinForms GUI toolkit on Windows. Unfortunately, Python.NET doesn't always keep up with the release schedule of Python itself. If you experience problems installing Toga, and you're using a recently-released version of Python, try downgrading to the previous minor release (e.g. 3.13.9 instead of 3.14.0).

If you are using Windows 10 and want to use a WebView to display web content, you will also need to install the [Edge WebView2 Evergreen Runtime.](https://developer.microsoft.com/en-us/microsoft-edge/webview2/#download) Windows 11 has this runtime installed by default.

## Installation

`toga-winforms` is installed automatically on Windows machines (machines that report `sys.platform == 'win32'`), or can be manually installed by running:

```console
$ python -m pip install toga-winforms
```

## Implementation details

The `toga-winforms` backend uses the [Windows Forms API](https://learn.microsoft.com/en-us/dotnet/desktop/winforms/?view=netdesktop-8.0).

The native .NET APIs are accessed using [Python.NET](http://pythonnet.github.io).

Dark mode is supported only when running on .NET Core; applications running on .NET Framework 4.x always use light mode. The color mode is configured once at startup and applies for the entirety of the application's runtime. Native dialogs do not yet support dark mode.

By default, `toga-winforms` follows the Windows system theme. You can override the theme manually by setting the `TOGA_WINFORMS_COLOR_MODE` environment variable (case-insensitive) before starting your application:

- `Dark` forces dark mode.
- `Light` forces light mode.
- `System` (the default) follows the Windows system setting.
