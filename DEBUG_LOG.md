# Debug log

Real errors found while building the tool, and how they were fixed.

## 1. Non-English column names crashed the tool on Windows

- **Found by:** running the CLI by hand with the columns `年齢` and `città`.
- **Error:** `UnicodeEncodeError: 'charmap' codec can't encode characters in position 21-22`.
  The exit code was 2, although the analysis and the report were fine.
- **Cause:** redirected output on Windows uses the cp1252 encoding, which has no Japanese
  characters, so `print()` failed.
- **Fix:** `main()` in `cli.py` sets `errors="backslashreplace"` on standard output. Characters
  that cannot be shown are printed as codes. The report itself is always UTF-8.
- **Test:** `test_names_the_console_cannot_print_do_not_crash`

## 2. A very long integer gave an unclear error

- **Found by:** running the CLI by hand with a 400-digit number in a numeric column.
- **Error:** `Unexpected error: OverflowError: int too large to convert to float`.
  The exit code 2 was right, but the message named neither the file nor the column.
- **Cause:** `load_csv()` only handled `ValueError`.
- **Fix:** it now handles `OverflowError` too and names the column and the file.
- **Test:** a 400-digit case in `test_exit_2_with_a_message_on_bad_input`

## 3. Threshold lines made the chart labels hard to read

- **Found by:** looking at the chart for `current_drift.csv`.
- **Error:** the dashed threshold lines ran through the text of labels next to short bars.
- **Cause:** the labels had no background, so the lines showed through them.
- **Fix:** the labels got a white background. This was reported as done but was not complete:
  see entry 4.

## 4. The fix for the chart labels was reported done but was not complete

- **Found by:** the user, looking at the chart for `current_drift.csv` again.
- **Error:** the threshold lines still crossed the labels "0.014 stable" and "0.006 stable".
- **Cause:** the white background from entry 3 only cut a gap in the lines. The labels were still
  placed on top of them. The image was checked too quickly and no test covered it.
- **Fix:** `draw_chart()` puts all labels in a column to the right of the plot, where no
  threshold line can reach them.
- **Test:** `test_threshold_lines_do_not_touch_the_labels` compares the positions of the labels
  and the lines. It fails with the old labels. The new PNG files were also checked by eye.

## 5. The new chart test failed although the chart was correct

- **Found by:** running pytest after the fix in entry 4.
- **Error:** `assert 940.95 <= 900.0`: a label seemed to be outside the image.
- **Cause:** the test called `figure.canvas.draw()`, which does nothing for a figure created
  without pyplot. The positions were measured before the layout was applied.
- **Fix:** the test calls `figure.draw_without_rendering()` instead.
