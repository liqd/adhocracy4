import React, { useEffect, useImperativeHandle, useRef } from 'react'
import { MapContainer, GeoJSON, useMap } from 'react-leaflet'
import MaplibreGlLayer from './MaplibreGlLayer'

const polygonStyle = {
  color: '#0076ae',
  weight: 2,
  opacity: 1,
  fillOpacity: 0.2
}

const MapLayers = ({ mapRef, attribution, baseUrl, polygon, omtToken }) => {
  const map = useMap()
  const polygonLayerRef = useRef(null)
  // forwarding our map ref
  // FIXME: do we need the ref?
  useImperativeHandle(mapRef, () => map)

  const fitPolygon = () => {
    const layer = polygonLayerRef.current
    if (!map || !layer) {
      return
    }
    const bounds = layer.getBounds()
    if (!bounds?.isValid()) {
      return
    }
    map.fitBounds(bounds)
    map.setMinZoom(map.getZoom())
  }

  const refCallback = (layer) => {
    polygonLayerRef.current = layer
    fitPolygon()
  }

  // Maps are sometimes rendered in hidden containers (tabs, accordions or
  // multi step forms). Leaflet then measures a 0x0 container, so fitting the
  // polygon on mount ends up at the lowest zoom. Fit again once the container
  // has a real size. The fit is deferred by one frame so animated reveals
  // (accordions, collapses) settle on their final size first.
  useEffect(() => {
    if (!map || typeof ResizeObserver === 'undefined') {
      return
    }

    const container = map.getContainer()
    let frame = null

    const observer = new ResizeObserver(() => {
      if (!container.clientWidth || !container.clientHeight) {
        if (frame) {
          window.cancelAnimationFrame(frame)
          frame = null
        }
        return
      }
      if (frame) {
        window.cancelAnimationFrame(frame)
      }
      frame = window.requestAnimationFrame(() => {
        frame = null
        observer.disconnect()
        map.invalidateSize()
        fitPolygon()
      })
    })
    observer.observe(container)

    return () => {
      if (frame) {
        window.cancelAnimationFrame(frame)
      }
      observer.disconnect()
    }
  }, [map])

  return (
    <>
      {map && polygon && (
        <GeoJSON style={polygonStyle} data={polygon} ref={refCallback} />
      )}
      <MaplibreGlLayer
        attribution={attribution}
        baseUrl={baseUrl}
        omtToken={omtToken}
      />
    </>
  )
}

const Map = React.forwardRef(function Map (
  { attribution, baseUrl, polygon, omtToken, children, ...rest },
  ref
) {
  return (
    <MapContainer style={{ minHeight: 300 }} zoom={13} maxZoom={18} {...rest}>
      <MapLayers
        mapRef={ref}
        attribution={attribution}
        baseUrl={baseUrl}
        polygon={polygon}
        omtToken={omtToken}
      />
      {children}
    </MapContainer>
  )
})

export default Map
