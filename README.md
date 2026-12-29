# Ahouba Studio Booth

Local photobooth with six supplied strip designs. Students start a session, preview and choose a design and photo count, capture each pose, review the finished strip, and print.

## Run

From this directory on macOS or Ubuntu

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Run `./launch.command` on macOS or `./launch.sh` on Ubuntu, then open http://127.0.0.1:5000. Restart the server after changing application files and refresh the browser.

Camera access begins only when **Take photos** is clicked. It ends after the last photo, on cancellation, or after inactivity. The browser plays a short shutter click when a photo is saved. Sound requires browser audio playback support.

## Designs and printing

The six designs are Film Border, Film Reel, Cream & Maroon, Flower Friends, Receipt, and Maroon Bookmark. Each has a three- and four-photo layout. Artwork and existing text are layered over captured photos where needed. The original files were flattened, so some overlapping decorations were manually isolated and may differ slightly from the source.

Prints use 600 × 1800 pixels with 300 DPI metadata for the supplied 2 × 6 inch designs. Printing uses the system CUPS `lp` command. Configure the printer with `BOOTH_PRINTER` or use the system default. Confirm custom paper support and measure a physical test print before the event.

## Camera and settings

Set `BOOTH_CAMERA` to the webcam index if needed. On macOS grant camera access to the terminal or launcher in System Settings. Edit `config.py` for countdown and reset timing. The supplied designs use a fixed 2 × 6 inch canvas.

## Tests

```sh
.venv/bin/python -m unittest discover -s tests -v
node tests/capture-flow.cjs
```

Tests use simulated camera frames and printing. They do not verify the physical webcam, printer, or browser audio.

The camera image is horizontally flipped once at capture by default, so the live preview and saved prints have the same orientation. If another webcam already outputs the desired orientation, launch with `BOOTH_FLIP_CAMERA=0 ./launch.command` on macOS or `BOOTH_FLIP_CAMERA=0 ./launch.sh` on Ubuntu.

## Direct strip printing

Print strip submits the 2 × 6-inch PNG directly through CUPS with a custom media size and no scaling. The printer and driver must support this size and the paper thickness. Load the strip using the printer's supported feed path and adjust the paper guides. Check the printer manual for minimum media dimensions and test a single sheet before the event.

## Razorpay payments

Choose identical copies at the print preview. One copy costs ₹100, two cost ₹150, and three cost ₹200. The payment button opens Razorpay Checkout for the selected total. The booth checks the order with Razorpay and submits the print only after a matching captured payment is reported. If printing fails, use **Check payment / retry print** to reuse the payment.

Open `razorpay_config.py` in your code editor and enter your Razorpay Key ID and Key Secret between the quotes. This local file is excluded from Git. Environment variables, if set, override the file.

```python
RAZORPAY_KEY_ID = "your_key_id"
RAZORPAY_KEY_SECRET = "your_key_secret"
```

Save the file and launch the booth normally. Keep the secret private.

On Ubuntu use `./launch.sh`. Enable automatic payment capture in your Razorpay account. Start with Test Mode credentials and a test checkout. Use Live Mode credentials for real payments. Checkout and payment status checks require internet access.

The local `photos/payments.sqlite3` ledger records order IDs, strip paths and print state. If the booth closes after payment or a print submission has an uncertain outcome, check the Razorpay dashboard and printer queue before manually printing or refunding. Unsubmitted records and their strips are retained for reconciliation. The app does not automatically recover an interrupted session after a restart.
## Test without a printer

In `config.py`, set `SIMULATE_PRINT = True` and restart the booth. Use Razorpay Test Mode keys and complete a simulated checkout. The booth confirms the payment, saves the strip PNG in `photos/` and displays **Print simulated**. It does not submit a printer job.

Set `SIMULATE_PRINT = False` before connecting a real printer. Simulation requires a test key and refuses live keys.

## Photo privacy

The booth prints locally and does not upload photos or offer QR downloads. Temporary strip files are removed after a successful print submission. Simulation outputs are kept in `photos/` for inspection and cleaned up according to the local retention setting. Failed or uncertain print jobs retain their files for operator reconciliation.

Previously saved download files remain subject to the existing six-hour cleanup. If you previously deployed the optional Supabase cleanup job, keep it running until any earlier uploads have expired and been removed.
