// Keep pretty-format in sync with the jest major used for snapshots.
import { plugins } from 'pretty-format'
import '@testing-library/jest-dom'

// React 18 and 19 generate different `useId` values (`:r0:`, `«r0»` and
// `_r_0_`, temporarily) and React 19 omits `value=""` on empty controlled
// inputs. Normalize both in snapshots so the same snapshots pass with either
// React version.
const { DOMElement } = plugins
const useIdPattern = /:r[0-9a-z]+:|«r[0-9a-z]+»|_r_[0-9a-z]+_/gi
let nextId = 0
const idMap = new Map()

const normalizeIds = (value) =>
  value.replace(useIdPattern, (match) => {
    if (!idMap.has(match)) {
      idMap.set(match, 'test-id-' + nextId)
      nextId += 1
    }
    return idMap.get(match)
  })

const isIdAttribute = (name) =>
  name === 'id' || name === 'for' || name.startsWith('aria-')

const isEmptyInputValue = (node, attribute) =>
  node instanceof HTMLInputElement &&
  attribute.name === 'value' &&
  attribute.value === ''

const attributeNeedsNormalization = (node, attribute) =>
  isEmptyInputValue(node, attribute) ||
  (isIdAttribute(attribute.name) &&
    attribute.value.search(useIdPattern) !== -1)

const elementsIn = (element) => [element, ...element.querySelectorAll('*')]

const needsNormalization = (element) =>
  elementsIn(element).some((node) =>
    Array.from(node.attributes).some((attribute) =>
      attributeNeedsNormalization(node, attribute)
    )
  )

expect.addSnapshotSerializer({
  test: (value) => value instanceof HTMLElement && needsNormalization(value),
  serialize: (value, config, indentation, depth, refs, printer) => {
    const clone = value.cloneNode(true)
    elementsIn(clone).forEach((node) => {
      Array.from(node.attributes).forEach((attribute) => {
        if (isEmptyInputValue(node, attribute)) {
          node.removeAttribute('value')
        } else if (
          isIdAttribute(attribute.name) &&
          attribute.value.search(useIdPattern) !== -1
        ) {
          node.setAttribute(attribute.name, normalizeIds(attribute.value))
        }
      })
    })
    return DOMElement.serialize(clone, config, indentation, depth, refs, printer)
  }
})

beforeEach(() => {
  nextId = 0
  idMap.clear()
})

if (typeof window.URL.createObjectURL === 'undefined') {
  window.URL.createObjectURL = () => {}
}
