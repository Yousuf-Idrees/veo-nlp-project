"""VEO's own NLP components (trained on our labelled EN/AR data, evaluated in docs/testing.md).

- lang_id:      language identification (Arabic / English / Arabizi)
- intent:       command understanding (new capture vs follow-up vs control)
- extract:      key information extraction (prices, dates, expiry, ...)
- doctype:      document type classification (receipt, menu, sign, medicine, ...)
- faithfulness: checks that an AI answer is supported by the OCR text
"""
