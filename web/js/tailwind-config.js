tailwind.config = {
  darkMode: "class",
  theme: {
    extend: {
      "colors": {
        "surface-container": "#f2ede5",
        "primary-container": "#1b3b6f",
        "secondary-container": "#bbcffd",
        "outline": "#747780",
        "surface-container-low": "#f8f3eb",
        "secondary": "#4b5e86",
        "error": "#ba1a1a",
        "background": "#fef9f0",
        "surface-container-high": "#ede7df",
        "surface-container-highest": "#e7e2da",
        "on-surface": "#1d1c17",
        "primary": "#002555",
        "surface-container-lowest": "#ffffff",
        "on-surface-variant": "#43474f",
        "error-container": "#ffdad6",
        "outline-variant": "#c4c6d1"
      },
      "borderRadius": { "DEFAULT": "0.25rem", "lg": "0.5rem", "xl": "0.75rem", "full": "9999px" },
      "spacing": {
        "space-sm": "0.5rem", "space-md": "0.75rem", "margin": "1.25rem", "space-lg": "1rem",
        "space-xs": "0.25rem", "margin-lg": "2rem", "space-xl": "1.5rem"
      },
      "fontFamily": {
        "body-md": ["Plus Jakarta Sans"], "label-md": ["Plus Jakarta Sans"], "headline-md": ["Plus Jakarta Sans"],
        "label-sm": ["Plus Jakarta Sans"], "title-sm": ["Plus Jakarta Sans"], "title-lg": ["Plus Jakarta Sans"],
        "data-mono": ["Plus Jakarta Sans"]
      },
      "fontSize": {
        "label-md": ["12px", { "lineHeight": "16px", "letterSpacing": "0.01em", "fontWeight": "500" }],
        "body-md": ["13px", { "lineHeight": "20px", "fontWeight": "400" }],
        "label-sm": ["11px", { "lineHeight": "14px", "letterSpacing": "0.04em", "fontWeight": "600" }],
        "title-sm": ["14px", { "lineHeight": "20px", "fontWeight": "600" }],
        "headline-md": ["20px", { "lineHeight": "28px", "letterSpacing": "-0.01em", "fontWeight": "600" }],
        "title-lg": ["16px", { "lineHeight": "24px", "letterSpacing": "-0.005em", "fontWeight": "600" }],
        "data-mono": ["12px", { "lineHeight": "16px", "letterSpacing": "0.02em", "fontWeight": "500" }]
      }
    }
  }
}
