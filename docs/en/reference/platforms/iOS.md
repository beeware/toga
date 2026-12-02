# iOS

The Toga backend for iOS is [`toga-iOS`](https://github.com/beeware/toga/tree/main/iOS).

## Prerequisites

`toga-iOS` requires iOS 12 or newer.

## Installation

`toga-iOS` must be manually installed into an iOS project; The recommended approach for deploying `toga-iOS` is to use [Briefcase](https://briefcase.readthedocs.org) to package your app.

## Implementation details

The `toga-iOS` backend uses the [UIKit Objective-C API](https://developer.apple.com/documentation/uikit).

The native APIs are accessed using [Rubicon Objective-C](https://rubicon-objc.readthedocs.io/).

## Platform-specific APIs

### App lifecycle hooks

iOS notifies an app of app-level lifecycle events (launch, memory warnings, termination, etc.) by calling methods on a `UIApplicationDelegate`. Toga's implementation of this delegate hands off each lifecycle method it receives to a same-named method on the iOS `App` implementation class, prefixed with `uikit_`. For example, the `applicationDidReceiveMemoryWarning:` notification is handled by `uikit_applicationDidReceiveMemoryWarning()` on the iOS App class.

An app can hook into a lifecycle event by defining a custom subclass of the iOS App implementation class, and registering it with [`toga.register_impl()`][toga.platform.register_impl]:

```python
import toga

if toga.backend == "toga_iOS":
    from toga_iOS.app import App as iOSApp

    @toga.register_impl("App")
    class MyiOSApp(iOSApp):
        def uikit_application_didFinishLaunchingWithOptions(
            self, application, launchOptions
        ):
            # ... custom logic before default Toga implementation ...
            result = super().uikit_application_didFinishLaunchingWithOptions(
                application, launchOptions
            )
            # ... custom logic after default Toga implementation ...
            return result
```

See [Registering implementations at runtime][register-impl-at-runtime] for more details.

Each hook receives the same arguments as the underlying delegate method (the `UIApplication` instance, plus any additional arguments). `uikit_application_didFinishLaunchingWithOptions()` already implements behavior required by Toga's cross-platform API (creating the app and showing the main window); if you override it, call the base implementation and return its result, as shown in the example above.

Toga uses the scene-based lifecycle, so iOS does not deliver the deprecated app-level activation and background notifications (such as `applicationDidBecomeActive:` or `applicationDidEnterBackground:`). Instead, iOS calls the equivalent methods on a `UIWindowSceneDelegate`, and Toga hands each of these off in the same way, to a `uikit_`-prefixed method on the iOS `App` implementation class. For example, `sceneDidEnterBackground:` is handled by `uikit_sceneDidEnterBackground()`. Each scene hook receives the `UIWindowScene` (plus any additional arguments).

`uikit_scene_willConnectToSession_options()` attaches Toga's main window to the scene, and the activation and foreground/background hooks deliver Toga's window focus and visibility events (`on_gain_focus`, `on_lose_focus`, `on_show` and `on_hide`). If you override one of these, call the base implementation. `uikit_scene_willConnectToSession_options()` also receives the scene delegate as its first argument, so that the window can be assigned to its `window` property.

Every method of `UIWindowSceneDelegate` (including those inherited from `UISceneDelegate`) has a hook, as does every `UIApplicationDelegate` method that iOS still calls under the scene lifecycle, with these exceptions:

* `application:supportedInterfaceOrientationsForWindow:` and `preferredWindowingControlStyleForScene:` are not implemented, because implementing them at all changes how UIKit behaves, and they have no neutral default.
* The legacy `UIStateRestoration` methods (such as `application:shouldSaveSecureApplicationState:`) are not implemented; scene-based apps restore state with `NSUserActivity`, through `uikit_stateRestorationActivityForScene()`.

Hooks whose delegate method takes a completion handler receive it as a Python callable, which must be called exactly once; the base implementations call it with a neutral value. Hooks that return a value to iOS return the same value iOS would assume if the method were not implemented.

`uikit_scene_openURLContexts()` receives URLs (such as documents sent from the Files app or a share sheet) while the app is running. A URL that launches the app arrives instead in the `URLContexts` of the `options` passed to `uikit_scene_willConnectToSession_options()`.

## Reference

<!-- rumdl-disable MD013 MD022 MD023 -->
::: toga_iOS.app.App
    options:
        show_root_heading: false
        show_root_toc_entry: false
        members:
            - uikit_application_willFinishLaunchingWithOptions
            - uikit_application_didFinishLaunchingWithOptions
            - uikit_applicationDidReceiveMemoryWarning
            - uikit_applicationSignificantTimeChange
            - uikit_applicationProtectedDataWillBecomeUnavailable
            - uikit_applicationProtectedDataDidBecomeAvailable
            - uikit_applicationWillTerminate
            - uikit_application_configurationForConnectingSceneSession_options
            - uikit_application_didDiscardSceneSessions
            - uikit_application_didRegisterForRemoteNotificationsWithDeviceToken
            - uikit_application_didFailToRegisterForRemoteNotificationsWithError
            - uikit_application_didReceiveRemoteNotification_fetchCompletionHandler
            - uikit_application_handleEventsForBackgroundURLSession_completionHandler
            - uikit_application_shouldAllowExtensionPointIdentifier
            - uikit_application_handlerForIntent
            - uikit_applicationShouldRequestHealthAuthorization
            - uikit_application_shouldAutomaticallyLocalizeKeyCommands
            - uikit_scene_willConnectToSession_options
            - uikit_sceneDidDisconnect
            - uikit_scene_openURLContexts
            - uikit_sceneDidBecomeActive
            - uikit_sceneWillResignActive
            - uikit_sceneDidEnterBackground
            - uikit_sceneWillEnterForeground
            - uikit_stateRestorationActivityForScene
            - uikit_scene_restoreInteractionStateWithUserActivity
            - uikit_scene_willContinueUserActivityWithType
            - uikit_scene_continueUserActivity
            - uikit_scene_didFailToContinueUserActivityWithType_error
            - uikit_scene_didUpdateUserActivity
            - uikit_windowScene_didUpdateCoordinateSpace_interfaceOrientation_traitCollection
            - uikit_windowScene_didUpdateEffectiveGeometry
            - uikit_windowScene_performActionForShortcutItem_completionHandler
            - uikit_windowScene_userDidAcceptCloudKitShareWithMetadata
