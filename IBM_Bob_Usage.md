# IBM Bob Usage Guide - Cabin Bin Space Packer

This document details how **IBM Bob** was utilized to build the **Cabin Bin Space Packer** application.

## 1. Role & Persona Definition
IBM Bob operated as a **Senior Python Desktop Developer** specializing in 2D rectangle packing algorithms, bounding box collision checks, and capacity indicator widgets in Tkinter.

## 2. Prompt Engineering Strategy
* **Volumetric Packing Logic:** Instructed Bob to sum the area units of placed suitcase rectangles against total overhead bin capacity.
* **Collision Detection:** Prevented suitcase pieces from overlapping inside the bin canvas view.

## 3. Iterative Refinement & Collaboration Workflow
1. **Bin Viewport:** Rendered an overhead storage bin outline on canvas.
2. **Suitcase Dragging:** Enabled dragging suitcase tiles into the bin while tracking remaining space.
3. **Capacity Gauge:** Added a live progress bar warning users if capacity exceeds 100%.

## 4. Verification & Testing
Tested area summation accuracy and verified overlap prevention rules.