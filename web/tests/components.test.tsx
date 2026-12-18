import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { OfferCard } from '../src/components/offer/OfferCard'
import { CandidateTable, ContributionBars } from '../src/components/explain/ExplainPanel'
import { LearnDiff } from '../src/components/explain/LearnDiff'
import { decision, diff } from './fixtures'

describe('OfferCard', () => {
  it('shows the offer, sponsor label and three response actions', async () => {
    const onRespond = vi.fn()
    render(<OfferCard res={decision} onRespond={onRespond} />)
    expect(screen.getByText('Reserve parking near the venue')).toBeInTheDocument()
    expect(screen.getByText(/Sponsored · ParkRight \(fictional\)/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Add parking' }))
    await userEvent.click(screen.getByRole('button', { name: 'No thanks' }))
    await userEvent.click(screen.getByRole('button', { name: 'Not relevant' }))
    expect(onRespond.mock.calls.map((c) => c[0])).toEqual(['accept', 'ignore', 'dismiss'])
  })
  it('hides actions once answered', () => {
    render(<OfferCard res={decision} outcome="dismiss" onRespond={vi.fn()} />)
    expect(screen.queryByRole('button', { name: 'Add parking' })).toBeNull()
    expect(screen.getByRole('status')).toHaveTextContent(/not relevant/i)
  })
  it('explains show-nothing', () => {
    render(<OfferCard res={{ ...decision, offer: null }} onRespond={vi.fn()} />)
    expect(screen.getByTestId('no-offer')).toHaveTextContent(/relevance floor/)
  })
})

describe('explainer', () => {
  it('lists every candidate with eligibility and filter reasons', () => {
    render(<CandidateTable res={decision} />)
    const rows = within(screen.getByTestId('candidate-table')).getAllByRole('row')
    expect(rows).toHaveLength(4) // header + 3
    expect(screen.getByText('retailer exclusion (competitor category)')).toBeInTheDocument()
    expect(screen.getByLabelText('chosen')).toBeInTheDocument()
    expect(screen.getByLabelText('below floor')).toBeInTheDocument()
    expect(screen.getByText('14.2%')).toBeInTheDocument()
  })
  it('renders signed contribution values', () => {
    render(<ContributionBars contributions={decision.explanation.contributions} />)
    expect(screen.getByText('+0.61')).toBeInTheDocument()
    expect(screen.getByText('-0.22')).toBeInTheDocument()
  })
  it('handles policies with no contributions', () => {
    render(<ContributionBars contributions={[]} />)
    expect(screen.getByText(/not a linear model/)).toBeInTheDocument()
  })
})

describe('LearnDiff', () => {
  it('shows before/after, capped note and rank movement', () => {
    render(<LearnDiff diff={diff} offers={[]} />)
    expect(screen.getByTestId('global-diff')).toHaveTextContent('14.20% → 15.00%')
    expect(screen.getByTestId('capped-note')).toBeInTheDocument()
    const list = screen.getByTestId('next-ranking')
    expect(within(list).getAllByRole('listitem')).toHaveLength(2)
    expect(within(list).getByLabelText('rank change ↑')).toBeInTheDocument() // ride_credit moved up
    expect(within(list).getByLabelText('rank change new')).toBeInTheDocument()
  })
})
