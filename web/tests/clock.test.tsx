import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ClockControl, DeviceToggle } from '../src/components/controls/ControlsBar'
import { SessionProvider, useSession } from '../src/stores/session'

function Probe() {
  const { hour, weekday, travel, state } = useSession()
  return <div data-testid="probe">{`${travel}|${hour}|${weekday}|${state.device}`}</div>
}

describe('controls', () => {
  beforeEach(() => localStorage.clear())
  it('time travel overrides the hour and weekday', async () => {
    render(
      <SessionProvider>
        <ClockControl />
        <Probe />
      </SessionProvider>,
    )
    await userEvent.click(screen.getByRole('button', { name: /\d\d:\d\d/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Time travel' }))
    await userEvent.selectOptions(screen.getByLabelText('Weekday'), '5')
    fireEvent.change(screen.getByLabelText('Hour of day'), { target: { value: '3' } })
    expect(screen.getByTestId('probe')).toHaveTextContent('true|3|5|')
  })
  it('device toggle exposes pressed state', async () => {
    render(
      <SessionProvider>
        <DeviceToggle />
        <Probe />
      </SessionProvider>,
    )
    await userEvent.click(screen.getByRole('button', { name: 'mobile' }))
    expect(screen.getByRole('button', { name: 'mobile' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByTestId('probe')).toHaveTextContent('mobile')
  })
})
