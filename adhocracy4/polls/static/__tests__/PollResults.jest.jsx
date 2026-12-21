import React from 'react'
import { render, screen } from '@testing-library/react'
import PollResults from '../PollDetail/PollResults.jsx'
import PollLikertResults from '../PollDetail/PollLikertResults.jsx'

jest.mock('react-slick', () => {
  return function MockSlider ({ children }) {
    return <div data-testid="mock-slider">{children}</div>
  }
})

describe('<PollResults> confidential', () => {
  test('shows only response count for confidential open question', () => {
    const question = {
      id: 1,
      label: 'Contact details',
      is_open: true,
      is_confidential: true,
      multiple_choice: false,
      choices: [],
      userChoices: [],
      answers: [],
      totalAnswerCount: 15,
      totalVoteCount: 0,
      totalVoteCountMulti: 0,
      other_choice_answers: []
    }

    const { container } = render(<PollResults question={question} />)

    expect(screen.getByRole('heading', { level: 2 })).toHaveTextContent('Contact details')
    expect(container.querySelector('.poll--confidential')).toBeInTheDocument()
    expect(screen.getByText(/response submitted/i)).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: /open answers carousel/i })).not.toBeInTheDocument()
  })

  test('shows only response count for confidential choice question', () => {
    const question = {
      id: 2,
      label: 'Sensitive choice',
      is_open: false,
      is_confidential: true,
      multiple_choice: false,
      choices: [{ id: 1, label: 'A', count: 0, is_other_choice: false }],
      userChoices: [1],
      answers: [],
      totalAnswerCount: 0,
      totalVoteCount: 8,
      totalVoteCountMulti: 8,
      other_choice_answers: []
    }

    const { container } = render(<PollResults question={question} />)

    expect(container.querySelector('.poll--confidential')).toBeInTheDocument()
    expect(screen.getByText(/response submitted/i)).toBeInTheDocument()
    expect(screen.queryByText('%')).not.toBeInTheDocument()
  })
})


describe('<PollResults> Likert', () => {
  const question = {
    id: 3,
    label: 'I like this poll',
    is_open: false,
    is_likert: true,
    questionType: 'likert',
    multiple_choice: false,
    is_confidential: false,
    userChoices: [13],
    totalVoteCount: 55,
    choices: [
      { id: 10, label: 'Strongly disagree', count: 10, is_likert_no_answer: false },
      { id: 11, label: 'Disagree', count: 5, is_likert_no_answer: false },
      { id: 12, label: 'Neither agree nor disagree', count: 5, is_likert_no_answer: false },
      { id: 13, label: 'Agree', count: 10, is_likert_no_answer: false },
      { id: 14, label: 'Strongly agree', count: 20, is_likert_no_answer: false },
      { id: 20, label: 'No answer', count: 5, is_likert_no_answer: true }
    ]
  }

  test('shows answer counts without percentages, summary cards or bar chart', () => {
    const { container } = render(<PollResults question={question} />)

    expect(screen.queryByText('%')).not.toBeInTheDocument()
    expect(container.querySelector('.poll-likert-result__bar')).not.toBeInTheDocument()
    expect(container.querySelector('.poll-likert-result__summary')).not.toBeInTheDocument()
    expect(screen.queryByText('Disagreement')).not.toBeInTheDocument()
    expect(screen.queryByText('Neutral')).not.toBeInTheDocument()
    expect(screen.queryByText('Agreement')).not.toBeInTheDocument()

    const legendItems = Array.from(
      container.querySelectorAll('.poll-likert-result__legend-item')
    )
    expect(legendItems).toHaveLength(5)
    expect(legendItems[0]).toHaveTextContent('Strongly disagree')
    expect(legendItems[0]).toHaveTextContent('10')
    expect(legendItems[4]).toHaveTextContent('Strongly agree')
    expect(legendItems[4]).toHaveTextContent('20')
  })

  test('shows every scale point with count in order in the expandable table', () => {
    const { container } = render(<PollResults question={question} />)
    const headers = Array.from(
      container.querySelectorAll('.poll-likert-result__table thead th')
    ).map((element) => element.textContent)
    expect(headers).toEqual(['Scale point', 'Count'])
    const rows = Array.from(container.querySelectorAll('.poll-likert-result__table tbody tr'))
    expect(rows).toHaveLength(5)
    expect(rows[0]).toHaveTextContent('Strongly disagree')
    expect(rows[0]).toHaveTextContent('10')
    expect(rows[1]).toHaveTextContent('Disagree')
    expect(rows[4]).toHaveTextContent('Strongly agree')
    expect(rows[4]).toHaveTextContent('20')
  })

  test('shows no answer count separately without percentages', () => {
    const { container } = render(<PollResults question={question} />)

    expect(screen.getByText('No answer')).toBeInTheDocument()
    const noAnswer = container.querySelector('.poll-likert-result__no-answer')
    expect(noAnswer).toHaveTextContent('5')
    expect(noAnswer).not.toHaveTextContent('%')
  })

  test('marks the submitted scale point', () => {
    const { container } = render(
      <PollResults question={{ ...question, userChoices: [13] }} />
    )

    const selectedLegend = container.querySelector(
      '.poll-likert-result__legend-item--selected'
    )
    expect(selectedLegend).toHaveTextContent('Agree')
    expect(selectedLegend).toHaveTextContent('Selected')

    const selectedRow = container.querySelector(
      '.poll-likert-result__row--selected'
    )
    expect(selectedRow).toHaveTextContent('Agree')
  })

  test('leaves every option unmarked when there is no user choice', () => {
    const { container } = render(
      <PollResults question={{ ...question, userChoices: [] }} />
    )

    expect(
      container.querySelector('.poll-likert-result__legend-item--selected')
    ).not.toBeInTheDocument()
    expect(
      container.querySelector('.poll-likert-result__row--selected')
    ).not.toBeInTheDocument()
    expect(
      container.querySelector('.poll-likert-result__no-answer--selected')
    ).not.toBeInTheDocument()
  })

  test('marks the no answer option when selected', () => {
    const { container } = render(
      <PollResults question={{ ...question, userChoices: [20] }} />
    )

    const noAnswer = container.querySelector('.poll-likert-result__no-answer')
    expect(noAnswer).toHaveClass('poll-likert-result__no-answer--selected')
    expect(noAnswer).toHaveTextContent('Selected')
  })

  test('detects Likert from is_likert when questionType is absent', () => {
    const withoutType = { ...question }
    delete withoutType.questionType
    const { container } = render(
      <PollResults question={{ ...withoutType, userChoices: [] }} />
    )

    expect(container.querySelector('.poll-likert-result__legend')).toBeInTheDocument()
    expect(container.querySelector('.poll-likert-result__details')).toBeInTheDocument()
  })
})

describe('<PollLikertResults>', () => {
  test('can be rendered directly', () => {
    render(<PollLikertResults question={{
      id: 1,
      label: 'Direct',
      is_likert: true,
      questionType: 'likert',
      choices: [
        { id: 1, label: 'A', count: 1, is_likert_no_answer: false },
        { id: 2, label: 'B', count: 1, is_likert_no_answer: false },
        { id: 3, label: 'C', count: 1, is_likert_no_answer: false },
        { id: 4, label: 'D', count: 1, is_likert_no_answer: false },
        { id: 5, label: 'E', count: 1, is_likert_no_answer: false }
      ],
      totalVoteCount: 5
    }} />)

    expect(screen.getByRole('heading', { name: 'Direct' })).toBeInTheDocument()
  })
})
