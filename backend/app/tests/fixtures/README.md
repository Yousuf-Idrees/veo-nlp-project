# OCR test fixtures (SYNTHETIC)

10 computer-generated stand-in images, each with a `.txt` holding the exact expected text.
They are NOT real OV7670 captures. Results on them must be labelled SIMULATED.

| File | Tests |
|---|---|
| en_sign_01 | English sign, white on green |
| en_page_01 | English book page, serif, numbers + date |
| en_label_01 | English product label, %, date |
| en_receipt_01 | English receipt, small monospace text, amounts |
| ar_sign_01 | Arabic sign |
| ar_page_01 | Arabic book page |
| ar_label_01 | Arabic label, Arabic-Indic digits |
| ar_menu_01 | Arabic menu, light on dark, prices |
| en_blurry_01 | Tiny + blurred: expect `low_quality`, never a guess |
| none_notext_01 | No text: expect `no_text` (empty .txt) |

Compare with whitespace normalized (collapse spaces, ignore line breaks). Degrade each image to OV7670 quality (160x120, 320x240 grayscale) in the test code, not here.
Add real phone photos with the same naming (`<lang>_<type>_<nn>.jpg` + `.txt`).
