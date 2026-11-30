import React, { useEffect, useImperativeHandle, useRef } from 'react'
import { MapContainer, GeoJSON, useMap } from 'react-leaflet'
import MaplibreGlLayer from './MaplibreGlLayer'

const polygonStyle = {
  color: '#0076ae',
  weight: 2,
  opacity: 1,
  fillOpacity: 0.2
}

const Map = React.forwardRef(function Map (
  { attribution, baseUrl, polygon, omtToken, children, ...rest },
  ref
) {
  const MapLayers = () => {
    const map = useMap()
    const polygonRef = useRef(null)
    // forwarding our map ref
    // FIXME: do we need the ref?
    useImperativeHandle(ref, () => map)

    const fitPolygon = () => {
      const polygon = polygonRef.current
      if (!map || !polygon) {
        return
      }
      const bounds = polygon.getBounds()
      if (!bounds?.isValid()) {
        return
      }
      map.fitBounds(bounds)
      map.setMinZoom(map.getZoom())
    }

    const refCallback = (polygon) => {
      polygonRef.current = polygon
      fitPolygon()
    }

    // Maps are sometimes rendered in hidden containers (tabs, accordions or
    // multi step forms). Leaflet then measures a 0x0 container, so fitting the
    // polygon on mount ends up at the lowest zoom. Fit again as soon as the
    // container has a real size.
    useEffect(() => {
      if (!map || typeof ResizeObserver === 'undefined') {
        return
      }
      const container = map.getContainer()
      const observer = new ResizeObserver(() => {
        if (!container.clientWidth || !container.clientHeight) {
          return
        }
        observer.disconnect()
        map.invalidateSize()
        fitPolygon()
      })
      observer.observe(container)
      return () => observer.disconnect()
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

  return (
    <MapContainer style={{ minHeight: 300 }} zoom={13} maxZoom={18} {...rest}>
      <MapLayers />
      {children}
    </MapContainer>
  )
})

export default Map
