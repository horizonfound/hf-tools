Sample photos for a brand-new Assistant (Nicole's v30, section 6; her five starter photos since v34, Nov 30)

This folder ships inside the plugin. Until a photographer's first post kit exists, the home page shows the
photos in here in the hello and the four tiles (Reels, Carousels, Stories, Post kits), with the small line
"Sample photos. Yours show up here after your first shoot." Once a first post kit exists they disappear on
their own. They never count in any number, the recap, the hello's facts or the posting queue, and show
nowhere else. With no photos in this folder the grey placeholders stay.

What is in here now (Nicole's own, chosen and framed by her, meant to ship):
- 01 header.jpg      the hello
- 02 reels.jpg       the Reels tile
- 03 carousels.jpg   the Carousels tile
- 04 stories.jpg     the Stories tile
- 05 post kits.jpg   the Post kits tile
- samples.json       her file, exactly as she sent it: "hello" and "tiles" say which photo goes where, and
                     "framing" says how each is framed by her hand ({x, y} the object-position in %, z the
                     zoom, the transform-origin at the same x% y%). A photo with her framing is drawn exactly
                     so; the faces guess and the 1.22 zoom are only for a photo she did not frame.

To change them:
- JPEG, about 1600 px on the long side, a few MB in all (each file must be under 6 MB).
- Her own photos with permission, or stock whose licence allows shipping the file inside a product.
- Plain file names (letters, numbers, spaces, dashes).
- Name every photo in samples.json ("hello", and one list for each of the four tiles in order) and give each
  its framing. A photo not named there is not shown. With no samples.json at all, the photos are laid out by
  themselves: the wide ones on the hello, the rest taking turns on the tiles, framed on their faces.
- No example shoot is made from them (her walkthrough videos cover that).

Only .jpg, .jpeg, .png and .webp files in this folder itself are used as photos; anything else (this file, a
folder, a hidden file, a link) is ignored. The page asks for a photo by its file name only, and the Assistant
serves only files that are in this folder by that exact name.
