Coin of the Realm texture atlas
===============================

coin.png is a 64x64 atlas used by the 3D coin model:
- Top-left 32x32: obverse (crown over crossed hammers)
- Top-right 32x32: reverse (mint mark and ring)
- Strip at y=32..39: reeded edge

The plugin has one gold denomination, so this atlas is the
complete coin design. Rebuild it with:
  python3 tools/build_coin_assets.py

Preview images are written to build/coin-previews.

The item model key stays cotr:coin, which loads
assets/cotr/items/coin.json. Existing coins keep that key.
