# Purchases

Test app for the [purchases service](https://toga.beeware.org/en/stable/reference/api/services/purchases.html).

The app sells one product, with the ID `history`. It shows whether you own the product, and logs each answer from the store. No real money is used, as long as you follow the setup below.

Toga only supports purchases on iOS and Android, so this example needs [Briefcase](https://briefcase.beeware.org).

## Testing on iOS

Xcode has a test store that runs on your computer. You don't need a developer account, or an internet connection once the app is built.

### iOS setup

1. In this directory, run:

    ```console
    $ briefcase create iOS
    $ briefcase open iOS
    ```

2. In Xcode, choose Product > Scheme > Edit Scheme. Select Run, then the Options tab.

3. In the StoreKit Configuration menu, add the `Purchases.storekit` file from this directory, and make sure it's selected.

4. Choose a simulator, and run the app from Xcode. The test store is only used when Xcode starts the app.

If "Get product" shows a `LookupError`, try a simulator with a different version of iOS. In an automated check with Xcode 26.3, the test store worked on iOS 18.4, but not on iOS 26.3.

### iOS steps

1. Press "Get product". The log shows `History, $4.99`.
2. Press "Buy", then close the purchase screen. The log shows `CANCELED`.
3. Press "Buy", then "Purchase". The log shows `PURCHASED`, and the app shows "Owned: yes".
4. Run the app from Xcode again. It shows "Owned: yes", and the log stays empty. If the log shows `PURCHASED`, Toga didn't confirm the purchase.
5. Press "Restore purchases". The log shows `restore: finished`.
6. In Xcode, choose Debug > StoreKit > Manage Transactions. Select the purchase, and refund it. The log shows `REVOKED`, and the app shows "Owned: no".
7. In Xcode, select `Purchases.storekit`, then Configuration Settings. Under Purchase Options, turn on Ask to Buy. Run the app again, press "Buy", and ask for permission. The log shows `PENDING`, and the app still shows "Owned: no".
8. In Manage Transactions, approve the purchase. The log shows `PURCHASED`, and the app shows "Owned: yes".

To start again, delete the app from the simulator, as well as the transactions in Xcode. If you only delete the transactions, the app still shows "Owned: yes". Toga keeps its saved copy when the App Store has no record of any purchase.

## Testing on Android

Android doesn't have a local test store. These steps use the Play Store, with test payments that are free. You need:

- a Play Console account, with a payments profile; and
- a device that has the Play Store, signed in to a Google account that you can use as a tester. The emulators that Briefcase creates don't have the Play Store.

### Android setup

1. In `pyproject.toml`, change `bundle` to one of your own. The app's package name is the bundle, followed by `.purchases`.

2. In Play Console, create an app. Then [build and sign this example](https://briefcase.beeware.org/en/stable/how-to/publishing/android/), and release it on the internal testing track. You can't create a product until Google has a version of the app that includes the Play Billing library.

3. Under Monetize with Play > Products > One-time products, create a product with the ID `history`. Give it a purchase option of the type Buy, and activate it.

4. In Play Console's License testing settings, add the tester's Google account. This makes its payments free, and lets it buy products in an app that wasn't installed from the Play Store.

5. In this directory, run:

    ```console
    $ briefcase run android
    ```

### Android steps

Check that the purchase screen offers test cards before you buy anything. If it doesn't, the account isn't a license tester, and the payment is real.

1. Press "Get product". The log shows the product's name and price.
2. Press "Buy", then close the purchase screen. The log shows `CANCELED`.
3. Press "Buy", and pay with the test card that always approves. The log shows `PURCHASED`, and the app shows "Owned: yes".
4. Wait 5 minutes, then close the app and start it again. It still shows "Owned: yes", and the log stays empty. Google refunds a test purchase after 3 minutes if Toga doesn't confirm it.
5. Press "Buy" again. The log shows `PURCHASED`, without asking you to pay.
6. Press "Restore purchases". The log shows `restore: finished`.
7. In Play Console, find the order, then refund and revoke it. Leave the app, and return to it. The log shows `REVOKED`, and the app shows "Owned: no".
8. Press "Buy", and pay with the slow test card that approves after a few minutes. The log shows `PENDING`, and the app still shows "Owned: no". Once the payment is approved, the log shows `PURCHASED`, and the app shows "Owned: yes".
