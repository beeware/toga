// StoreKit 2 can only be used from Swift, so this class makes the parts that Toga needs
// available to Python. Briefcase copies this file into the app's Xcode project, and
// toga_iOS.services.purchases calls it.

import StoreKit

/// Purchases are described by dictionaries with a product_id, and a status, which is the
/// name of a Toga PurchaseStatus. If the product has been bought, there's also an id and
/// a date. Completion handlers can be called on any thread.
@available(iOS 15.0, *)
@objc(TogaStoreKit)
public class TogaStoreKit: NSObject {
    /// Set the handler to call with each purchase that changes outside the app, such as a
    /// refund, or a parent approving a purchase.
    @objc(setUpdateHandler:)
    public static func setUpdateHandler(_ handler: @escaping ([String: Any]) -> Void) {
        Task {
            for await result in Transaction.updates {
                guard let transaction = try? result.payloadValue else { continue }
                handler(describe(transaction))
                if transaction.revocationDate != nil {
                    // Toga only confirms purchases.
                    await transaction.finish()
                }
            }
        }
    }

    /// Get the purchases that the user owns, and whether each one has been confirmed.
    ///
    /// StoreKit can fail to list anything, without reporting an error. Refunded purchases
    /// stay in the user's history, so if that's empty as well, the completion handler is
    /// called with nil, rather than saying that the user no longer owns anything.
    @objc(purchases:)
    public static func purchases(_ completion: @escaping ([[String: Any]]?) -> Void) {
        Task {
            var purchases: [UInt64: [String: Any]] = [:]
            for await result in Transaction.currentEntitlements {
                guard let transaction = try? result.payloadValue else { continue }
                purchases[transaction.originalID] = describe(transaction)
                purchases[transaction.originalID]?["confirmed"] = true
            }
            for await result in Transaction.unfinished {
                guard let transaction = try? result.payloadValue,
                    transaction.revocationDate == nil
                else { continue }
                purchases[transaction.originalID] = describe(transaction)
                purchases[transaction.originalID]?["confirmed"] = false
            }
            if purchases.isEmpty, await !hasHistory() {
                completion(nil)
            } else {
                completion(Array(purchases.values))
            }
        }
    }

    private static func hasHistory() async -> Bool {
        for await _ in Transaction.all {
            return true
        }
        return false
    }

    /// Ask the App Store for the user's latest purchases, which can ask them to sign in.
    /// The completion handler is called with a description of the error, or nil.
    @objc(sync:)
    public static func sync(_ completion: @escaping (String?) -> Void) {
        Task {
            do {
                try await AppStore.sync()
                completion(nil)
            } catch {
                completion("\(error)")
            }
        }
    }

    /// Get a product's title, description and price. The completion handler is called
    /// with nil if there's no such product, or an error if the App Store can't be reached.
    @objc(product:completion:)
    public static func product(
        _ id: String, completion: @escaping ([String: String]?) -> Void
    ) {
        Task {
            do {
                let product = try await Product.products(for: [id]).first
                completion(
                    product.map {
                        [
                            "title": $0.displayName,
                            "description": $0.description,
                            "price": $0.displayPrice,
                        ]
                    })
            } catch {
                completion(["error": "\(error)"])
            }
        }
    }

    /// Show the App Store's purchase screen. The completion handler is called with the
    /// purchase, which includes a description of the error if it failed.
    @objc(buy:completion:)
    public static func buy(_ id: String, completion: @escaping ([String: Any]) -> Void) {
        Task { @MainActor in
            var purchase: [String: Any] = ["product_id": id]
            do {
                guard let product = try await Product.products(for: [id]).first else {
                    throw Product.PurchaseError.productUnavailable
                }
                switch try await product.purchase() {
                case .success(let result):
                    purchase = describe(try result.payloadValue)
                case .pending:
                    purchase["status"] = "PENDING"
                case .userCancelled:
                    purchase["status"] = "CANCELED"
                @unknown default:
                    throw StoreKitError.unknown
                }
            } catch StoreKitError.userCancelled {
                purchase["status"] = "CANCELED"
            } catch {
                purchase["status"] = "FAILED"
                purchase["error"] = "\(error)"
            }
            completion(purchase)
        }
    }

    /// Tell the App Store that the app has given the user what they bought.
    @objc(confirm:)
    public static func confirm(_ id: String) {
        Task {
            for await result in Transaction.unfinished {
                if let transaction = try? result.payloadValue,
                    String(transaction.originalID) == id
                {
                    await transaction.finish()
                }
            }
        }
    }

    private static func describe(_ transaction: Transaction) -> [String: Any] {
        [
            // Restoring a purchase can give it a new ID, but not a new original ID.
            "id": String(transaction.originalID),
            "product_id": transaction.productID,
            "status": transaction.revocationDate == nil ? "PURCHASED" : "REVOKED",
            "date": transaction.originalPurchaseDate.timeIntervalSince1970,
        ]
    }
}
