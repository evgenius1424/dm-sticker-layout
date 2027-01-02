# Prepare Freiform Sticker checkout

## Open Express Freiform

Use [Sticker Express-Abholung](https://foto.dm.de/express-abholung-foto/sticker.html) for kiosk printing with a QR code. Before handing off checkout, verify a checkout summary identifying Express and the intended branch. A lab delivery date or a summary labeled only **Abholung im dm-Markt** indicates regular pickup. Stop there and return to the Express product.

For Express Freiform, follow **Jetzt loslegen** on the Express product page to its [configurator](https://foto.dm.de/onsite/freiform-sticker-konfigurator.html), then **Weiter**. Select the requested dm store when prompted; verify a preselected store before ordering. The observed editor is landscape and uses a different sheet size and bleed from standard Freiform; see [setup](setup.md#pack-and-render). Do not use the standard adapter's hardcoded product or geometry. For each distinct sheet, create a fresh Express project, upload and align it using the [editor checklist](editor.md), then add it to the same basket. Verify each preview and that the basket contains the intended different sheets, not copies of one.

## Finish in the separate dm window

Use this after [placing a sheet with one command](editor.md#place-a-sheet-with-one-command). Each sheet waits in its own tab with **Vorschau** open. Do not click through the checkout yourself. Give the user these steps in their language, with the number of sheets and copies:

1. In the dm window, check the picture and click **In den Warenkorb**. The basket opens by itself. With several sheets, repeat this in every tab, one after the other.
2. In **Warenkorb**, check that every sheet is there once, as **Freiform Sticker Express-Abholung**, and set the number of copies under **Menge**.
3. Click **Zur Kasse**. dm asks the user to sign in or register first.
4. Before paying, check the store, the total and that the order still says Express. A delivery date means regular lab pickup: go back and do not order.
5. Order and pay. dm's confirmation has the pickup code for the photo station.

The drafts and the basket exist only in this window, so it must stay open until the order is done. Offer to help if a step looks different, based on what the user tells you. From here on, run no more `browser.mjs` commands.

## Continue in the editor's browser session

This section is for your own browser tool. After `browser.mjs place`, use [the separate dm window](#finish-in-the-separate-dm-window) instead.

1. **Basket.** Check the editor warnings and the intended number of copies. When the user asks for the basket or further, click **In den Warenkorb** to open the print preview, verify it, then click **In den Warenkorb** again to add. Use a separate editor project per design. After each add, wait for the cart transition or confirmation and verify the matching Freiform line, design thumbnail, orientation and quantity in **Warenkorb**. If an add times out or the tab reloads, check the basket before retrying. Leave unrelated items alone. If you cannot reconcile whether the new line was added, stop before a duplicate add.
2. **Checkout.** When asked to prepare checkout, continue with **Zur Kasse**. If dm has already filled in the correct store and billing details, continue with **Weiter** to the order summary. If sign-in, a challenge, billing details or another private field is required, hand browser control to the user at that step. Keep any unrelated basket items intact and flag them during review.
3. **Review and hand off.** Verify the sheet designs, quantities, Express fulfillment, store and total shown before purchase. Hand browser control to the user and leave dm open at the last verified pre-purchase step. The user reviews the total, uses **Zahlungspflichtig bestellen**, and completes any payment directly with dm. Prior approval does not change this handoff. If the user asks about an existing order or an uncertain submission, direct them to **Mein Konto → Bestellungen** or **Auftragsstatus** to check privately.
4. **Pickup.** The user opens dm’s confirmation or confirmation email and uses the pickup QR code or **Abholcode** at the store. Direct the user there for the current retrieval period and terminal instructions. End agent browser inspection at handoff. Keep the confirmation page, email and codes out of browser snapshots, screenshots, downloads, logs and chat. If ordering is requested, report the verified pre-purchase state and where the user can finish.

The [checkout UI](https://foto.dm.de/checkout.html) supplies the current labels and available steps. The Playwright placement adapter ends at editor alignment.
