import React from 'react'
import { fireEvent, render, screen } from '@testing-library/react'
import ChoosePointMap from '../ChoosePointMap'

jest.mock('../AddressSearch', () => ({
  __esModule: true,
  default: () => <div data-testid="address-search" />
}))

jest.mock('../AddMarkerControl', () => ({
  __esModule: true,
  default: () => <div data-testid="add-marker-control" />
}))

jest.mock('../../../../static/Alert', () => ({
  __esModule: true,
  default: () => <div data-testid="alert" />
}))

const controlButton = document.createElement('button')
controlButton.className = 'a4-show-my-location__button'
const container = document.createElement('div')
container.appendChild(controlButton)

const FakeBaseMap = React.forwardRef(function FakeBaseMap (props, ref) {
  React.useImperativeHandle(ref, () => ({
    getContainer: () => container
  }))
  return <div data-testid="map">{props.children}</div>
})

describe('ChoosePointMap', () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  test('renders the plain address search without the location button', () => {
    render(<ChoosePointMap BaseMap={FakeBaseMap} apiUrl="/api/geodata/search" input={null} />)

    expect(screen.getByTestId('address-search')).toBeTruthy()
    expect(screen.getByTestId('add-marker-control')).toBeTruthy()
    expect(screen.queryByRole('button', { name: /show my location/i })).toBeNull()
    expect(document.querySelector('.a4-choose-point-map__search')).toBeNull()
  })

  test('renders the labelled location button and triggers the location control', () => {
    const onClick = jest.fn()
    controlButton.addEventListener('click', onClick)

    render(
      <ChoosePointMap
        BaseMap={FakeBaseMap}
        apiUrl="/api/geodata/search"
        input={null}
        showMyLocation
        showMyLocationLabel="Meinen Standort"
      />
    )

    const button = screen.getByRole('button', { name: 'Meinen Standort' })
    expect(document.querySelector('.a4-choose-point-map__search')).toBeTruthy()
    expect(screen.getByTestId('address-search')).toBeTruthy()

    fireEvent.click(button)
    expect(onClick).toHaveBeenCalledTimes(1)
  })
})
