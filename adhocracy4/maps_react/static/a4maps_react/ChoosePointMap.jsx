import django from 'django'
import React, { useRef, useState } from 'react'
import AddressSearch from './AddressSearch'
import Map from './Map'
import AddMarkerControl from './AddMarkerControl'
import Alert from '../../../static/Alert'

const error = django.gettext('The chosen address is outside this map\'s bounds. Please choose another one.')
const defaultShowMyLocationLabel = django.gettext('Show my location')

/**
 * Choose-point map with the address search, optionally with a labelled button
 * that triggers the "show my location" control of the map.
 *
 * @param {object} props
 * @param {boolean} [props.showMyLocation] - Render the labelled location button
 *   next to the address search. The map must render a ShowMyLocationControl.
 * @param {string} [props.showMyLocationLabel] - Label of the location button.
 */
const ChoosePointMap = ({
  BaseMap = Map,
  apiUrl,
  input,
  showMyLocation: withShowMyLocation = false,
  showMyLocationLabel = defaultShowMyLocationLabel,
  ...mapProps
}) => {
  const mapRef = useRef(null)
  const controlRef = useRef(null)
  const [showOutsideBoundsError, setShowOutsideBoundsError] = useState(false)

  const flyToCoordinates = (coordinates) => {
    const map = mapRef.current
    if (map) {
      map.getContainer().scrollIntoView({ behavior: 'smooth', block: 'center' })
      map.flyTo(coordinates, 18)
    }
  }

  // The location control lives inside the map, the labelled button is rendered
  // next to the address search and forwards the click to that control.
  const handleShowMyLocationClick = () => {
    const container = mapRef.current?.getContainer()
    const button = container?.querySelector('.a4-show-my-location__button')
    button?.click()
  }

  const addressSearch = (
    <AddressSearch
      apiUrl={apiUrl}
      onSelectAddress={(feature) => {
        if (controlRef.current && controlRef.current.updateMarker({
          lat: feature.geometry.coordinates[1],
          lng: feature.geometry.coordinates[0]
        })) {
          setShowOutsideBoundsError(false)
          flyToCoordinates(feature.geometry.coordinates.toReversed())
        } else {
          setShowOutsideBoundsError(true)
        }
      }}
      onChangeInput={() => {
        if (showOutsideBoundsError) {
          setShowOutsideBoundsError(false)
        }
      }}
    />
  )

  return (
    <div className="a4-choose-point-map">
      {withShowMyLocation ? (
        <div className="a4-choose-point-map__search">
          {addressSearch}
          <button
            type="button"
            className="a4-choose-point-map__location"
            onClick={handleShowMyLocationClick}
          >
            <i className="fas fa-location-crosshairs" aria-hidden="true" />
            {showMyLocationLabel}
          </button>
        </div>
      ) : addressSearch}
      {showOutsideBoundsError && <Alert type="danger" message={error} />}
      <BaseMap {...mapProps} ref={mapRef} id="choose-point">
        <AddMarkerControl
          point={mapProps.point}
          input={input}
          markerConstraints={mapProps.polygon}
          onDragEnd={() => setShowOutsideBoundsError(false)}
          ref={controlRef}
        />
      </BaseMap>
    </div>
  )
}

export default ChoosePointMap
