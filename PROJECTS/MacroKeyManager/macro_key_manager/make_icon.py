from PIL import Image, ImageDraw

img = Image.open("assets/icons/source.png").convert("RGBA")
w, h = img.size

# Cut off a dark caption bar at the bottom, if there is one
gray = img.convert("L")
for y in range(h // 2, h):
    if sum(gray.getpixel((x, y)) < 200 for x in range(w)) > w * 0.9:
        img = img.crop((0, 0, w, y))
        break

# Make the outside background transparent (the inside of the hand stays white)
img = Image.new("RGBA", (img.width + 2, img.height + 2), "white").copy() if False else img
bordered = Image.new("RGBA", (img.width + 2, img.height + 2), (255, 255, 255, 255))
bordered.paste(img, (1, 1))
ImageDraw.floodfill(bordered, (0, 0), (0, 0, 0, 0), thresh=60)

# Trim and center on a square canvas
hand = bordered.crop(bordered.getchannel("A").getbbox())
side = max(hand.size)
square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
square.paste(hand, ((side - hand.width) // 2, (side - hand.height) // 2))
square = square.resize((256, 256), Image.LANCZOS)

square.save("assets/icons/app.png")
square.save("assets/icons/app.ico",
            sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("Icon created")