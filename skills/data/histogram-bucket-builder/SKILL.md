---
name: histogram-bucket-builder
description: Use when you have a plain list of numbers and need histogram buckets with counts and an ASCII bar chart, choosing either a bucket count or a fixed bucket width.
---

# Histogram Bucket Builder

Turns a list of numbers into histogram buckets: either a fixed number of equal-width buckets or
buckets of a width you choose. Prints the range, the count and a bar per bucket, so you can see
a distribution without opening a spreadsheet.

## When to use

- Eyeballing the spread of response times, prices or ages in a pasted list.
- Choosing bucket edges before building a chart.
- Checking whether a dataset is skewed before computing a mean.

Not for: weighted histograms, 2D histograms, or streaming data.

## Inputs

- `--values`: comma-separated numbers.
- `--bins`: number of equal-width buckets, or
- `--width`: fixed bucket width (the last bucket holds the maximum).
- `--bar-width`: characters of the longest bar, default 30.

## Steps

1. **Paste** the numbers as a comma-separated list.
2. **Run**:

   ```bash
   python3 scripts/histogram_buckets.py --values 1,2,2,3,7,8,9,20 --width 5
   ```

3. **Read** the shape: a long right tail, a spike, or two peaks are visible at a glance.

## Expected output

```
8 values, min 1, max 20, 4 buckets
     1.00 - 6.00         4  ##############################
     6.00 - 11.00        3  ######################
    11.00 - 16.00        0  
    16.00 - 21.00        1  ########
```

Exit status: 0 on success, 2 on bad input.

## Worked example

```bash
$ python3 scripts/histogram_buckets.py --values 1,2,2,3,7,8,9,20 --width 5
8 values, min 1, max 20, 4 buckets
     1.00 - 6.00         4  ##############################
     6.00 - 11.00        3  ######################
    11.00 - 16.00        0  
    16.00 - 21.00        1  ########
$ echo $?
0
```

The gap between 9 and 20 is obvious in the empty bucket. Using `--bins 4` instead gives
equal-width buckets of 4.75: the 16-21 outlier merges into a 15.25-20 bucket with the same
counts (4, 3, 0, 1).

## Failure cases

- **Single value**: `--values 5 --bins 3` has zero range; the width falls back to 1 and the
  value lands in the first bucket.
- **Maximum in the last bucket**: the last bucket is closed on the right so the maximum is
  never dropped; every other bucket is half-open.
- **Both `--bins` and `--width`**: `--bins` wins; pass only one.
- **Zero or negative width**: exit 2.

## Verify

```bash
python3 scripts/histogram_buckets.py --self-test
```

Asserts that counts sum to the input size in both modes, the exact width-mode counts, the
single-value case, and rejection of empty input and bad bucket counts.
