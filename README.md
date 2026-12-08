# ID document verification API examples for Python: OCR, MRZ, barcode and document liveness

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB?logo=python&logoColor=white)
[![API docs](https://img.shields.io/badge/docs-veristack.id-155737)](https://veristack.id/docs?utm_source=github&utm_medium=readme&utm_campaign=id-document-verification-api-python&utm_content=badge#document)

Runnable Python examples and a browser demo for the [Veristack ID document recognition API](https://veristack.id/apis/id-document-recognition?utm_source=github&utm_medium=readme&utm_campaign=id-document-verification-api-python&utm_content=intro). Classify passports, ID cards and driver's licenses, extract their data with OCR, MRZ and barcode parsing, crop the portrait, batch-export documents to CSV, and check document authenticity (screen recaptures, photocopies, portrait swaps) with document liveness. Python 3.9+, only `requests`.

**[Get an API key](https://veristack.id/get-api-key?utm_source=github&utm_medium=readme&utm_campaign=id-document-verification-api-python&utm_content=quicklinks)** |
**[API reference](https://veristack.id/docs?utm_source=github&utm_medium=readme&utm_campaign=id-document-verification-api-python&utm_content=quicklinks#document)** |
**[Try it in the browser](https://veristack.id/playground?utm_source=github&utm_medium=readme&utm_campaign=id-document-verification-api-python&utm_content=quicklinks)** |
**[Step-by-step guide](https://veristack.id/guides/read-id-document-mrz?utm_source=github&utm_medium=readme&utm_campaign=id-document-verification-api-python&utm_content=quicklinks)**

| Endpoint | What it does | Client method |
|---|---|---|
| `POST /document/read` | Classifies the ID, reads its fields, checks expiry and MRZ consistency, crops the portrait | `read_document(front, back=None)` |
| `POST /document/liveness` | Checks for screen recaptures, photocopies and portrait swaps | `document_liveness(front, back=None)` |

Both endpoints take `multipart/form-data` with the front image in `images`. A second `images`
file is the back side.

## Setup

```bash
python -m venv .venv && .venv\Scripts\activate      # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                              # macOS/Linux: cp; then set VERISTACK_API_KEY
```

## Command-line examples

With no arguments, each script uses the specimen documents in `samples/`.

```bash
python examples/read.py                              # NV license front + back
python examples/read.py id_front.jpg id_back.jpg     # add --json for the raw response
python examples/liveness.py passport.jpg
python examples/verify.py id_front.jpg id_back.jpg   # read + liveness in parallel -> APPROVE / REVIEW / REJECT
python examples/batch.py ./my-scans                  # every image in a folder -> out/documents.csv
```

`read.py` saves every image crop (portrait, signature, page crops) to `out/<name>/`. You can
pass the portrait to the face demo's `compare.py` to match it against a selfie.

## Browser demo

```bash
python web/server.py      # http://localhost:3042
```

It has three tabs. **Read document** shows the fields, checks, MRZ, barcode, detected zones
and crops. **Document liveness** shows each page's security groups and checks. **Full check**
runs both endpoints and gives one decision. `web/server.py` forwards only the two document
endpoints and adds `X-API-Key` on the server. The page (`web/public/`) is HTML and JavaScript.
It uses `web/lib/parse.js`, the JavaScript twin of `veristack/parse.py`.

## Using the client

```python
from concurrent.futures import ThreadPoolExecutor
from veristack import Veristack, parse_read, parse_liveness, decide

vs = Veristack(api_key="...")
with ThreadPoolExecutor(2) as pool:
    r = pool.submit(vs.read_document, "front.jpg", "back.jpg")
    l = pool.submit(vs.document_liveness, "front.jpg", "back.jpg")
    read, live = parse_read(r.result()), parse_liveness(l.result())

read["fields"]["documentNumber"]   # "I1234568"
read["portrait"]                   # base64 JPEG of the face photo
decide(read, live)                 # {"decision": "REVIEW", "reasons": ["document expired"]}
```

## Reading the responses

- In `/document/read`, check status numbers mean `1` passed, `0` failed and `2` not checked. `errorCode` is `0` when the request was processed.
- `ocr` fields depend on the document type. Documents with an MRZ or a barcode also return `mrz` and `barcode` blocks. A document that isn't recognised has no `documentName`.
- In `/document/liveness`, `security.overall` is `success` or `fail`. Any other value means no supported document was recognised.
- The `decide()` rules are demo logic, not Veristack policy. Adapt them to your own risk rules.
- Errors: `401` means a bad key, `402` means the balance is too low, `502` means the engine is unreachable.

The sample images are specimen documents with sample data.

## Learn more

- [Product page](https://veristack.id/apis/id-document-recognition?utm_source=github&utm_medium=readme&utm_campaign=id-document-verification-api-python&utm_content=learn-more)
- [Guide: Read an ID document and its MRZ](https://veristack.id/guides/read-id-document-mrz?utm_source=github&utm_medium=readme&utm_campaign=id-document-verification-api-python&utm_content=learn-more)
- [Document Liveness API](https://veristack.id/apis/document-liveness?utm_source=github&utm_medium=readme&utm_campaign=id-document-verification-api-python&utm_content=learn-more)
- [KYC onboarding use case](https://veristack.id/use-cases/kyc-onboarding?utm_source=github&utm_medium=readme&utm_campaign=id-document-verification-api-python&utm_content=learn-more)
- [Marketplace user verification use case](https://veristack.id/use-cases/marketplace-user-verification?utm_source=github&utm_medium=readme&utm_campaign=id-document-verification-api-python&utm_content=learn-more)
- [API reference](https://veristack.id/docs?utm_source=github&utm_medium=readme&utm_campaign=id-document-verification-api-python&utm_content=learn-more#document)
- [Pricing](https://veristack.id/pricing?utm_source=github&utm_medium=readme&utm_campaign=id-document-verification-api-python&utm_content=learn-more)

## Other Veristack examples

- [Face recognition (JavaScript)](https://github.com/veristack-ai/face-recognition-api-javascript)
- [Face recognition (Python)](https://github.com/veristack-ai/face-recognition-api-python)
- [ID document verification (JavaScript)](https://github.com/veristack-ai/id-document-verification-api-javascript)
- [Synthetic test documents (JavaScript)](https://github.com/veristack-ai/synthetic-test-documents-api-javascript)
- [Synthetic test documents (Python)](https://github.com/veristack-ai/synthetic-test-documents-api-python)

## About Veristack

[Veristack](https://veristack.id/?utm_source=github&utm_medium=readme&utm_campaign=id-document-verification-api-python&utm_content=about) provides developer APIs for face recognition, face liveness,
ID document verification and synthetic test documents, all behind one API key.
Questions or integration help: [veristack.id](https://veristack.id/?utm_source=github&utm_medium=readme&utm_campaign=id-document-verification-api-python&utm_content=contact).
