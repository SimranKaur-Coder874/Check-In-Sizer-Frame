# IBM Bob Usage Guide - Check-In Sizer Frame

This document explains how **IBM Bob** assisted in building the **Check-In Sizer Frame** application using Pygame.

## 1. Role & Persona Definition
IBM Bob acted as a **Senior Pygame Developer** specializing in bounding box dimension comparisons, slider-driven visual scaling, and pass/fail state feedback in Pygame.

## 2. Prompt Engineering Strategy
* **Dimension Comparison Engine:** Instructed Bob to evaluate bag width, height, and depth against maximum airline sizer limits.
* **Pygame Rendering Loop:** Maintained a smooth 60fps game loop rendering the baggage sizer gauge and sliding bag rectangle.

## 3. Iterative Refinement & Collaboration Workflow
1. **Pygame Window Setup:** Initialized a check-in counter workspace canvas.
2. **Slider Bindings:** Connected baggage dimension sliders to visual rectangle scaling routines.
3. **Pass/Fail Indicator:** Added clear color-coded status badges (Green Pass / Red Fail) based on sizer limits.

## 4. Verification & Testing
Tested dimension constraint logic across various carry-on and checked-baggage size combinations.