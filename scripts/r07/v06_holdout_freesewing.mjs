// Export reviewed FreeSewing Huey outer fabric cuts without laying them out.
import { createRequire } from 'node:module'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

const FLATNESS_MM = 0.05
const CUTS = [
  ['huey.front', 2],
  ['huey.sleeve', 2],
  ['huey.pocket', 2],
  ['huey.hood', 4],
]
const point = ({ x, y }) => [x, y]
const midpoint = ([ax, ay], [bx, by]) => [(ax + bx) / 2, (ay + by) / 2]

function distanceToSegment([x, y], [ax, ay], [bx, by]) {
  const dx = bx - ax
  const dy = by - ay
  const lengthSquared = dx ** 2 + dy ** 2
  const t = lengthSquared ? Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / lengthSquared)) : 0
  return Math.hypot(x - ax - t * dx, y - ay - t * dy)
}

function flattenCubic(a, b, c, d, vertices, depth = 0) {
  if (Math.max(distanceToSegment(b, a, d), distanceToSegment(c, a, d)) <= FLATNESS_MM) {
    vertices.push(d)
    return
  }
  if (depth >= 20) throw new Error('Failed to flatten cut curve')
  const ab = midpoint(a, b)
  const bc = midpoint(b, c)
  const cd = midpoint(c, d)
  const left = midpoint(ab, bc)
  const right = midpoint(bc, cd)
  const middle = midpoint(left, right)
  flattenCubic(a, ab, left, middle, vertices, depth + 1)
  flattenCubic(middle, right, cd, d, vertices, depth + 1)
}

function extract(id, quantity, part) {
  const seamAllowance = part?.paths.sa
  if (part?.hidden || seamAllowance?.attributes.list.class?.join(' ') !== 'fabric sa') {
    throw new Error(`Missing reviewed fabric cut path ${id}`)
  }
  const [start, ...ops] = seamAllowance.ops
  const close = ops.pop()
  if (start.type !== 'move' || close?.type !== 'close') throw new Error(`Unclosed path ${id}`)
  const vertices = [point(start.to)]
  const path = [{ type: 'move', to: vertices[0] }]
  for (const op of ops) {
    const to = point(op.to)
    if (op.type === 'curve') {
      const cp1 = point(op.cp1)
      const cp2 = point(op.cp2)
      path.push({ type: 'curve', cp1, cp2, to })
      flattenCubic(vertices.at(-1), cp1, cp2, to, vertices)
    } else if (op.type === 'line') {
      path.push({ type: 'line', to })
      vertices.push(to)
    } else {
      throw new Error(`Unexpected path command ${op.type} in ${id}`)
    }
  }
  path.push({ type: 'close' })
  if (!vertices.every((xy) => xy.every(Number.isFinite))) throw new Error(`Non-finite coordinates in ${id}`)
  return { id, quantity, path, vertices }
}

const [installRoot] = process.argv.slice(2)
if (!installRoot) throw new Error('Pass the pinned npm installation directory')
const requireFromInstall = createRequire(resolve(installRoot, 'package.json'))
const esm = (specifier) => import(pathToFileURL(requireFromInstall.resolve(specifier)))
const [{ Huey }, { cisMaleAdult40 }] = await Promise.all([
  esm('@freesewing/huey'),
  esm('@freesewing/models'),
])
const settings = { measurements: cisMaleAdult40, sa: 10, complete: true }
const draft = new Huey(settings).draft()
const cuts = CUTS.map(([id, quantity]) => extract(id, quantity, draft.parts[0][id]))
process.stdout.write(JSON.stringify({ units: 'mm', settings, flatness_mm: FLATNESS_MM, cuts }, null, 2) + '\n')
