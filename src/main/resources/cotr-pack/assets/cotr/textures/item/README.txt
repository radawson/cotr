Coin of the Realm texture atlas
===============================

coin.png is a 64x64 atlas used by the 3D coin model:
- Top-left 32x32: obverse (crown over crossed hammers)
- Top-right 32x32: reverse (mint mark and ring)
- Strip at y=32..39: reeded edge

coin_bag.png is the 64x64 Bag of Coins icon.
coin_purse.png, coin_purse_partial.png, and coin_purse_full.png
are the 64x64 Coin Purse fill states.

Rebuild coin art with:
  python3 tools/build_coin_assets.py
Rebuild bag and purse icons with:
  python3 tools/build_currency_icons.py

Preview images are written to build/coin-previews.

The item model key stays cotr:coin, which loads
assets/cotr/items/coin.json. Existing coins keep that key.
