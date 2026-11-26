/**
 * build-favicons.cjs
 * Generates favicon assets from assets/images/Iconbrowser-LangkahTani.png:
 *   - favicon-16x16.png, favicon-32x32.png (transparent, glyph fills ~92%)
 *   - favicon.png (192x192)
 *   - apple-touch-icon.png (180x180, white background)
 *   - favicon.ico (multi-size: 16/32/48, PNG-compressed entries)
 *
 * Pure Node (zlib only) - no external image dependencies.
 * Usage: node scripts/build-favicons.cjs
 */
const fs = require('fs')
const path = require('path')
const zlib = require('zlib')

const SRC = path.resolve(__dirname, '../assets/images/Iconbrowser-LangkahTani.png')
const OUT = path.resolve(__dirname, '../public')

// ---------- PNG decode ----------
function decodePNG(buf) {
  let pos = 8
  let width, height, bitDepth, colorType, interlace
  const idat = []
  let palette = null
  let trns = null
  while (pos < buf.length) {
    const len = buf.readUInt32BE(pos)
    const type = buf.toString('ascii', pos + 4, pos + 8)
    const data = buf.subarray(pos + 8, pos + 8 + len)
    if (type === 'IHDR') {
      width = data.readUInt32BE(0)
      height = data.readUInt32BE(4)
      bitDepth = data[8]
      colorType = data[9]
      interlace = data[12]
    } else if (type === 'PLTE') palette = Buffer.from(data)
    else if (type === 'tRNS') trns = Buffer.from(data)
    else if (type === 'IDAT') idat.push(data)
    else if (type === 'IEND') break
    pos += 12 + len
  }
  if (bitDepth !== 8) throw new Error('Unsupported bit depth: ' + bitDepth)
  if (interlace) throw new Error('Interlaced PNG not supported')
  const channels = { 0: 1, 2: 3, 3: 1, 4: 2, 6: 4 }[colorType]
  if (!channels) throw new Error('Unsupported color type: ' + colorType)

  const raw = zlib.inflateSync(Buffer.concat(idat))
  const stride = width * channels
  const out = Buffer.alloc(width * height * 4)
  const prev = Buffer.alloc(stride)
  let rp = 0
  for (let y = 0; y < height; y++) {
    const filter = raw[rp++]
    const cur = Buffer.from(raw.subarray(rp, rp + stride))
    rp += stride
    for (let i = 0; i < stride; i++) {
      const a = i >= channels ? cur[i - channels] : 0
      const b = prev[i]
      const c = i >= channels ? prev[i - channels] : 0
      if (filter === 1) cur[i] = (cur[i] + a) & 0xff
      else if (filter === 2) cur[i] = (cur[i] + b) & 0xff
      else if (filter === 3) cur[i] = (cur[i] + ((a + b) >> 1)) & 0xff
      else if (filter === 4) {
        const p = a + b - c
        const pa = Math.abs(p - a)
        const pb = Math.abs(p - b)
        const pc = Math.abs(p - c)
        const pr = pa <= pb && pa <= pc ? a : pb <= pc ? b : c
        cur[i] = (cur[i] + pr) & 0xff
      }
    }
    prev.set(cur)
    for (let x = 0; x < width; x++) {
      const o = x * channels
      const d = (y * width + x) * 4
      if (colorType === 6) {
        out[d] = cur[o]; out[d + 1] = cur[o + 1]; out[d + 2] = cur[o + 2]; out[d + 3] = cur[o + 3]
      } else if (colorType === 2) {
        out[d] = cur[o]; out[d + 1] = cur[o + 1]; out[d + 2] = cur[o + 2]; out[d + 3] = 255
      } else if (colorType === 0) {
        out[d] = out[d + 1] = out[d + 2] = cur[o]; out[d + 3] = 255
      } else if (colorType === 4) {
        out[d] = out[d + 1] = out[d + 2] = cur[o]; out[d + 3] = cur[o + 1]
      } else if (colorType === 3) {
        const idx = cur[o]
        out[d] = palette[idx * 3]; out[d + 1] = palette[idx * 3 + 1]; out[d + 2] = palette[idx * 3 + 2]
        out[d + 3] = trns && idx < trns.length ? trns[idx] : 255
      }
    }
  }
  return { width, height, data: out }
}

// ---------- Bounding box ----------
// Trim uniform background by flood-fill from edges (tolerance-based),
// falling back to alpha-based trim for fully transparent margins.
function contentBBox(img) {
  const { width: w, height: h, data } = img
  const corner = (x, y) => {
    const o = (y * w + x) * 4
    return [data[o], data[o + 1], data[o + 2], data[o + 3]]
  }
  const corners = [corner(0, 0), corner(w - 1, 0), corner(0, h - 1), corner(w - 1, h - 1)]
  const opaqueCorners = corners.filter((c) => c[3] > 250).length

  const isBg = new Uint8Array(w * h)
  if (opaqueCorners >= 3) {
    // Near-uniform opaque background: flood fill from all edge pixels
    const tol = 14
    const ref = corners[0]
    const stack = []
    for (let x = 0; x < w; x++) { stack.push(x, 0, x, h - 1) }
    for (let y = 0; y < h; y++) { stack.push(0, y, w - 1, y) }
    const near = (o) =>
      Math.abs(data[o] - ref[0]) <= tol &&
      Math.abs(data[o + 1] - ref[1]) <= tol &&
      Math.abs(data[o + 2] - ref[2]) <= tol
    while (stack.length) {
      const y = stack.pop()
      const x = stack.pop()
      if (x < 0 || y < 0 || x >= w || y >= h) continue
      const p = y * w + x
      if (isBg[p]) continue
      if (!near(p * 4)) continue
      isBg[p] = 1
      stack.push(x + 1, y, x - 1, y, x, y + 1, x, y - 1)
    }
  } else {
    // Transparent margins: mark transparent pixels as background
    for (let p = 0; p < w * h; p++) if (data[p * 4 + 3] <= 8) isBg[p] = 1
  }

  let minX = w, minY = h, maxX = -1, maxY = -1
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      if (!isBg[y * w + x]) {
        if (x < minX) minX = x
        if (x > maxX) maxX = x
        if (y < minY) minY = y
        if (y > maxY) maxY = y
      }
    }
  }
  if (maxX < 0) return { x: 0, y: 0, w, h }
  return { x: minX, y: minY, w: maxX - minX + 1, h: maxY - minY + 1 }
}

function crop(img, box) {
  const out = Buffer.alloc(box.w * box.h * 4)
  for (let y = 0; y < box.h; y++) {
    const src = ((box.y + y) * img.width + box.x) * 4
    img.data.copy(out, y * box.w * 4, src, src + box.w * 4)
  }
  return { width: box.w, height: box.h, data: out }
}

// ---------- Resize (area-average, alpha-premultiplied) ----------
function resizeArea(src, dw, dh) {
  const sw = src.width, sh = src.height
  const dst = Buffer.alloc(dw * dh * 4)
  for (let dy = 0; dy < dh; dy++) {
    const y0 = Math.floor(dy * sh / dh)
    const y1 = Math.min(sh, Math.max(y0 + 1, Math.ceil((dy + 1) * sh / dh)))
    for (let dx = 0; dx < dw; dx++) {
      const x0 = Math.floor(dx * sw / dw)
      const x1 = Math.min(sw, Math.max(x0 + 1, Math.ceil((dx + 1) * sw / dw)))
      let r = 0, g = 0, b = 0, a = 0
      for (let y = y0; y < y1; y++) {
        for (let x = x0; x < x1; x++) {
          const o = (y * sw + x) * 4
          const al = src.data[o + 3] / 255
          r += src.data[o] * al
          g += src.data[o + 1] * al
          b += src.data[o + 2] * al
          a += al
        }
      }
      const d = (dy * dw + dx) * 4
      if (a > 0) {
        dst[d] = Math.round(r / a)
        dst[d + 1] = Math.round(g / a)
        dst[d + 2] = Math.round(b / a)
        dst[d + 3] = Math.round(255 * Math.min(1, a / ((x1 - x0) * (y1 - y0))))
      }
    }
  }
  return dst
}

// Fit content into a square canvas at `fill` ratio, centered
function fitSquare(img, size, fill) {
  const inner = Math.round(size * fill)
  const scale = inner / Math.max(img.width, img.height)
  const rw = Math.max(1, Math.round(img.width * scale))
  const rh = Math.max(1, Math.round(img.height * scale))
  const resized = resizeArea(img, rw, rh)
  const canvas = Buffer.alloc(size * size * 4)
  const ox = Math.floor((size - rw) / 2)
  const oy = Math.floor((size - rh) / 2)
  for (let y = 0; y < rh; y++) {
    for (let x = 0; x < rw; x++) {
      const s = (y * rw + x) * 4
      const d = ((oy + y) * size + (ox + x)) * 4
      canvas[d] = resized[s]
      canvas[d + 1] = resized[s + 1]
      canvas[d + 2] = resized[s + 2]
      canvas[d + 3] = resized[s + 3]
    }
  }
  return { width: size, height: size, data: canvas }
}

function onWhite(img) {
  const d = img.data
  for (let i = 0; i < d.length; i += 4) {
    const a = d[i + 3] / 255
    d[i] = Math.round(d[i] * a + 255 * (1 - a))
    d[i + 1] = Math.round(d[i + 1] * a + 255 * (1 - a))
    d[i + 2] = Math.round(d[i + 2] * a + 255 * (1 - a))
    d[i + 3] = 255
  }
  return img
}

// ---------- PNG encode ----------
const CRC_TABLE = (() => {
  const t = new Uint32Array(256)
  for (let n = 0; n < 256; n++) {
    let c = n
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1
    t[n] = c >>> 0
  }
  return t
})()

function crc32(buf) {
  let c = 0xffffffff
  for (let i = 0; i < buf.length; i++) c = CRC_TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8)
  return (c ^ 0xffffffff) >>> 0
}

function chunk(type, data) {
  const t = Buffer.from(type, 'ascii')
  const len = Buffer.alloc(4)
  len.writeUInt32BE(data.length, 0)
  const crc = Buffer.alloc(4)
  crc.writeUInt32BE(crc32(Buffer.concat([t, data])), 0)
  return Buffer.concat([len, t, data, crc])
}

function encodePNG(img) {
  const { width: w, height: h, data } = img
  const stride = w * 4
  const raw = Buffer.alloc((stride + 1) * h)
  for (let y = 0; y < h; y++) {
    raw[y * (stride + 1)] = 0
    data.copy(raw, y * (stride + 1) + 1, y * stride, (y + 1) * stride)
  }
  const ihdr = Buffer.alloc(13)
  ihdr.writeUInt32BE(w, 0)
  ihdr.writeUInt32BE(h, 4)
  ihdr[8] = 8
  ihdr[9] = 6
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk('IHDR', ihdr),
    chunk('IDAT', zlib.deflateSync(raw, { level: 9 })),
    chunk('IEND', Buffer.alloc(0)),
  ])
}

// ---------- ICO (multi-size, PNG entries) ----------
function buildIco(images) {
  const header = Buffer.alloc(6)
  header.writeUInt16LE(1, 2)
  header.writeUInt16LE(images.length, 4)
  let offset = 6 + 16 * images.length
  const entries = []
  const datas = []
  for (const { size, png } of images) {
    const e = Buffer.alloc(16)
    e[0] = size >= 256 ? 0 : size
    e[1] = size >= 256 ? 0 : size
    e.writeUInt16LE(1, 4)
    e.writeUInt16LE(32, 6)
    e.writeUInt32LE(png.length, 8)
    e.writeUInt32LE(offset, 12)
    entries.push(e)
    datas.push(png)
    offset += png.length
  }
  return Buffer.concat([header, ...entries, ...datas])
}

// ---------- Main ----------
const src = decodePNG(fs.readFileSync(SRC))
const box = contentBBox(src)
console.log(`source: ${src.width}x${src.height}, content box: ${box.w}x${box.h} at (${box.x},${box.y})`)
console.log(`content fills ${((box.w / src.width) * 100).toFixed(1)}% x ${((box.h / src.height) * 100).toFixed(1)}% of canvas`)

const trimmed = crop(src, box)
const transparent = (size) => encodePNG(fitSquare(trimmed, size, 0.92))
const opaque = (size, fill) => encodePNG(onWhite(fitSquare(trimmed, size, fill)))

fs.mkdirSync(OUT, { recursive: true })
fs.writeFileSync(path.join(OUT, 'favicon-16x16.png'), transparent(16))
fs.writeFileSync(path.join(OUT, 'favicon-32x32.png'), transparent(32))
fs.writeFileSync(path.join(OUT, 'favicon.png'), transparent(192))
fs.writeFileSync(path.join(OUT, 'apple-touch-icon.png'), opaque(180, 0.86))
fs.writeFileSync(
  path.join(OUT, 'favicon.ico'),
  buildIco([16, 32, 48].map((s) => ({ size: s, png: transparent(s) }))),
)
console.log('written:', fs.readdirSync(OUT).join(', '))
