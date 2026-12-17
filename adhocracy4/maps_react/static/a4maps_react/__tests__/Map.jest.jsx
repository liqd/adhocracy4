import React from 'react'
import { act, render, screen } from '@testing-library/react'
import Map from '../Map'

export const polygonData = {
  type: 'Feature',
  properties: {},
  geometry: {
    type: 'Polygon',
    coordinates: [
      [
        [0, 0],
        [10, 0],
        [10, 10],
        [0, 10]
      ]
    ]
  }
}

const mockContainer = document.createElement('div')
const mockDisconnect = jest.fn()
const mockFitBounds = jest.fn()
const mockInvalidateSize = jest.fn()
const mockSetMinZoom = jest.fn()
const mockGetBounds = jest.fn(() => ({ isValid: () => true }))

const mockMap = {
  getContainer: () => mockContainer,
  getZoom: () => 13,
  fitBounds: mockFitBounds,
  invalidateSize: mockInvalidateSize,
  setMinZoom: mockSetMinZoom
}

const mockLayer = { getBounds: mockGetBounds }

let mockResizeCallback
let mockAnimationFrame

class MockResizeObserver {
  constructor (callback) {
    mockResizeCallback = callback
  }

  observe () {}

  disconnect () {
    mockDisconnect()
  }
}

jest.mock('../MaplibreGlLayer', () => ({
  __esModule: true,
  default: () => null
}))

jest.mock('react-leaflet', () => {
  const React = require('react')

  return {
    useMap: () => mockMap,
    MapContainer: ({ children }) => <div data-testid="map">{children}</div>,
    GeoJSON: React.forwardRef(function MockGeoJSON (props, ref) {
      React.useImperativeHandle(ref, () => mockLayer)
      return <div data-testid="geojson" />
    })
  }
})

const setContainerSize = (width, height) => {
  Object.defineProperty(mockContainer, 'clientWidth', {
    configurable: true,
    value: width
  })
  Object.defineProperty(mockContainer, 'clientHeight', {
    configurable: true,
    value: height
  })
}

const revealMap = () => {
  act(() => mockResizeCallback())
  act(() => mockAnimationFrame())
}

describe('Map component tests', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockResizeCallback = undefined
    mockAnimationFrame = undefined
    global.ResizeObserver = MockResizeObserver
    window.requestAnimationFrame = (callback) => {
      mockAnimationFrame = callback
      return 1
    }
    window.cancelAnimationFrame = () => {
      mockAnimationFrame = undefined
    }
    setContainerSize(0, 0)
  })

  test('component renders', () => {
    render(<Map />)
    const mapNode = screen.getByTestId('map')

    expect(mapNode).toBeTruthy()
  })

  test('renders map with GeoJSON when polygon prop is provided', () => {
    render(<Map polygon={polygonData} />)
    const geoJsonNode = screen.getByTestId('geojson')

    expect(geoJsonNode).toBeTruthy()
  })

  test('does not render GeoJSON when polygon prop is not provided', () => {
    render(<Map />)
    const geoJsonNode = screen.queryByTestId('geojson')

    expect(geoJsonNode).toBeFalsy()
  })

  test('fits the polygon again when the container becomes visible', () => {
    render(<Map polygon={polygonData} />)

    // Mounted while hidden: the first fit ran against a 0x0 container.
    expect(mockFitBounds).toHaveBeenCalledTimes(1)

    act(() => mockResizeCallback())
    expect(mockInvalidateSize).not.toHaveBeenCalled()

    setContainerSize(500, 300)
    revealMap()

    expect(mockInvalidateSize).toHaveBeenCalledTimes(1)
    expect(mockFitBounds).toHaveBeenCalledTimes(2)
    expect(mockSetMinZoom).toHaveBeenCalled()
    expect(mockDisconnect).toHaveBeenCalled()
  })

  test('waits for animated reveals to settle before fitting', () => {
    setContainerSize(500, 300)
    render(<Map polygon={polygonData} />)
    jest.clearAllMocks()

    act(() => mockResizeCallback())
    // The reveal is still animating, so the frame is replaced by a new size.
    setContainerSize(700, 300)
    act(() => mockResizeCallback())
    act(() => mockAnimationFrame())

    expect(mockInvalidateSize).toHaveBeenCalledTimes(1)
    expect(mockFitBounds).toHaveBeenCalledTimes(1)
  })

  test('does not fit when there is no polygon', () => {
    render(<Map />)
    setContainerSize(500, 300)

    revealMap()

    expect(mockInvalidateSize).toHaveBeenCalledTimes(1)
    expect(mockFitBounds).not.toHaveBeenCalled()
  })

  test('does not fit invalid bounds', () => {
    mockGetBounds.mockReturnValue({ isValid: () => false })
    render(<Map polygon={polygonData} />)
    setContainerSize(500, 300)

    revealMap()

    expect(mockInvalidateSize).toHaveBeenCalledTimes(1)
    expect(mockFitBounds).not.toHaveBeenCalled()

    mockGetBounds.mockReturnValue({ isValid: () => true })
  })
})
