# [Horizon](https://github.com/Thysrael/Horizon/tree/d90bdd6f7ab5be3619d661e1e4c64fc903191637)

MIT License

Copyright (c) 2026 Thysrael

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## Source release

FundRadar uses Horizon's RSS reader, local Ollama client and Webhook infrastructure through the adapters under `fundradar/bridge`. Horizon is installed as a pinned dependency. FundRadar is an independent project with no implied endorsement.

The source archive contains no prebuilt runtime, models or OCR data. Dependencies installed from uv.lock carry their own terms. See [PDFium via pypdfium2](https://github.com/pypdfium2-team/pypdfium2) and [tesserocr](https://github.com/sirfz/tesserocr) for native component notices. Optional [Tesseract Chinese training data](https://github.com/tesseract-ocr/tessdata_fast/tree/4.1.0) is retrieved with its Apache-2.0 license by tools/setup_ocr.py. Check each component's redistribution terms before bundling dependencies.

Names and marks of third-party services belong to their respective owners. The project license does not cover filings, fund holdings, feeds or other third-party content.

## [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)

MIT License

Copyright (c) 2024 Anthropic, PBC

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## License boundaries

The FundRadar MITNC-1.0 license applies to FundRadar's original work starting with v0.6.0 Beta. It does not change the rights granted in the third-party licenses above or earlier MIT releases. The license template is the [frozen MITNC-1.0 text from The Shop](https://github.com/the-shop/mitnc/blob/v1.1/versions/MITNC-1.0/LICENSE) with FundRadar's copyright line. The custom identifier is LicenseRef-MITNC-1.0.
