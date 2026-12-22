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

  test('shows numbered scale rows with percentages and fill bars', () => {
    const { container } = render(<PollResults question={question} />)

    const items = Array.from(
      container.querySelectorAll('.poll-likert-result__item')
    )
    expect(items).toHaveLength(5)

    const expected = [
      ['1', 'Strongly disagree', '20%'],
      ['2', 'Disagree', '10%'],
      ['3', 'Neither agree nor disagree', '10%'],
      ['4', 'Agree', '20%'],
      ['5', 'Strongly agree', '40%']
    ]

    expected.forEach(([number, label, percentage], index) => {
      expect(items[index].querySelector('.poll-likert-result__number')).toHaveTextContent(number)
      expect(items[index].querySelector('.poll-likert-result__label')).toHaveTextContent(label)
      expect(items[index].querySelector('.poll-likert-result__value')).toHaveTextContent(percentage)
      expect(items[index].querySelector('.poll-likert-result__fill')).toHaveStyle({
        width: percentage
      })
    })
  })

  test('does not render removed summary, details table or no answer rows', () => {
    const { container } = render(<PollResults question={question} />)

    expect(container.querySelector('.poll-likert-result__bar')).not.toBeInTheDocument()
    expect(container.querySelector('.poll-likert-result__summary')).not.toBeInTheDocument()
    expect(container.querySelector('.poll-likert-result__details')).not.toBeInTheDocument()
    expect(container.querySelector('.poll-likert-result__table')).not.toBeInTheDocument()
    expect(container.querySelector('.poll-likert-result__no-answer')).not.toBeInTheDocument()
    expect(screen.queryByText('No answer')).not.toBeInTheDocument()
    expect(screen.queryByText('Show details')).not.toBeInTheDocument()
    expect(container.querySelector('.a4-muted')).toBeInTheDocument()
  })

  test('marks the submitted scale point', () => {
    const { container } = render(
      <PollResults question={{ ...question, userChoices: [13] }} />
    )

    const selectedItems = container.querySelectorAll(
      '.poll-likert-result__item--selected'
    )
    expect(selectedItems).toHaveLength(1)
    expect(selectedItems[0]).toHaveTextContent('Agree')
    expect(selectedItems[0]).toHaveTextContent('Selected')
    expect(selectedItems[0].querySelector('.poll-likert-result__indicator i')).toBeInTheDocument()
  })

  test('leaves every option unmarked when there is no user choice or only no answer was chosen', () => {
    const { container, rerender } = render(
      <PollResults question={{ ...question, userChoices: [] }} />
    )

    expect(
      container.querySelector('.poll-likert-result__item--selected')
    ).not.toBeInTheDocument()

    rerender(<PollResults question={{ ...question, userChoices: [20] }} />)

    expect(
      container.querySelector('.poll-likert-result__item--selected')
    ).not.toBeInTheDocument()
  })

  test('shows zero percent when no scale answers exist', () => {
    const withoutCounts = {
      ...question,
      choices: question.choices.map((choice) => ({ ...choice, count: 0 }))
    }
    const { container } = render(
      <PollResults question={withoutCounts} />
    )

    const values = Array.from(
      container.querySelectorAll('.poll-likert-result__value')
    )
    expect(values).toHaveLength(5)
    values.forEach((value) => expect(value).toHaveTextContent('0%'))
    container.querySelectorAll('.poll-likert-result__fill').forEach((fill) => {
      expect(fill).toHaveStyle({ width: '0%' })
    })
  })

  test('detects Likert from is_likert when questionType is absent', () => {
    const withoutType = { ...question }
    delete withoutType.questionType
    const { container } = render(
      <PollResults question={{ ...withoutType, userChoices: [] }} />
    )

    expect(container.querySelector('.poll-likert-result__list')).toBeInTheDocument()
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
