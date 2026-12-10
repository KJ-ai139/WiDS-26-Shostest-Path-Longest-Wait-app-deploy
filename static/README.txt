Optional custom page background.

Put ONE image here named background.jpg (or .jpeg, .png, .webp). The app picks it up automatically and
puts a dark overlay on top so the text stays readable. Without a file, the app uses its built-in gradient.

Tips:
- Around 1920x1080, a dark and low-detail image, under 500 KB.
- How dark the overlay is: set bg_dim in the Settings tab (0 = no overlay, 0.9 = almost black; default 0.55).
- If it does not show on Streamlit Cloud, check that .streamlit/config.toml still has
  enableStaticServing = true under [server].
