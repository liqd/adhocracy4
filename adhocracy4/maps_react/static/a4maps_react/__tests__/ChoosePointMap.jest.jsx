import React from 'react'
import { fireEvent, render, screen } from '@testing-library/react'
import ChoosePointMap from '../ChoosePointMap'

jest.mock('../AddressSearch', () => ({
  __esModule: true,
  default: () => <div data-testid="address-search" />
}))

jest.mock('../AddMarkerControl', () => {
  const React = require('react')
  return {
    __esModule: true,
    default: React.forwardRef(function MockAddMarkerControl (props, ref) {
      React.useImperativeHandle(ref, () => ({
        updateMarker: () => true
      }))
      return <div data-testid="add-marker-control" />
    })
  }
})

jest.mock('../../../../static/Alert', () => ({
  __esModule: true,
  default: () => <div data-testid="alert" />
}))

const createBaseMap = (container) => React.forwardRef(function FakeBaseMap (props, ref) {
  React.useImperativeHandle(ref, () => ({
    getContainer: () => container
  }))
  return <div data-testid="map">{props.children}</div>
})

const createContainer = () => {
  const container = document.createElement('div')
  const controlButton = document.createElement('button')
  controlButton.className = 'a4-show-my-location__button'
  container.appendChild(controlButton)
  return { container, controlButton }
}

describe('ChoosePointMap', () => {
  test('renders the plain address search without the location button', () => {
    const { container } = createContainer()

    render(
      <ChoosePointMap
        BaseMap={createBaseMap(container)}
        apiUrl="/api/geodata/search"
        input={null}
      />
    )

    expect(screen.getByTestId('address-search')).toBeTruthy()
    expect(screen.getByTestId('add-marker-control')).toBeTruthy()
    expect(screen.queryByRole('button', { name: /show my location/i })).toBeNull()
    expect(document.querySelector('.a4-choose-point-map__search')).toBeNull()
  })

  test('renders the labelled location button and triggers the location control', () => {
    const { container, controlButton } = createContainer()
    const onClick = jest.fn()
    controlButton.addEventListener('click', onClick)

    render(
      <ChoosePointMap
        BaseMap={createBaseMap(container)}
        apiUrl="/api/geodata/search"
        input={null}
        showMyLocation
        showMyLocationLabel="Meinen Standort"
      />
    )

    const button = screen.getByRole('button', { name: 'Meinen Standort' })
    expect(button.getAttribute('type')).toBe('button')
    expect(document.querySelector('.a4-choose-point-map__search')).toBeTruthy()
    expect(screen.getByTestId('address-search')).toBeTruthy()

    fireEvent.click(button)
    expect(onClick).toHaveBeenCalledTimes(1)

    controlButton.removeEventListener('click', onClick)
  })

  test('does nothing when the map has no location control', () => {
    const container = document.createElement('div')

    render(
      <ChoosePointMap
        BaseMap={createBaseMap(container)}
        apiUrl="/api/geodata/search"
        input={null}
        showMyLocation
        showMyLocationLabel="Meinen Standort"
      />
    )

    expect(() => fireEvent.click(screen.getByRole('button', { name: 'Meinen Standort' }))).not.toThrow()
  })
})
