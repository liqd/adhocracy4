import React from 'react'
import { render, screen } from '@testing-library/react'
import PollResults from '../PollDetail/PollResults.jsx'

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

  test('reuses ChoiceRow result rows with numbering, percentages and fill bars', () => {
    const { container } = render(<PollResults question={question} />)

    const items = Array.from(
      container.querySelectorAll('.poll-choice--result')
    )
    expect(items).toHaveLength(6)
    expect(container.querySelectorAll('.poll-choice__number')).toHaveLength(5)

    const expected = [
      ['1', 'Strongly disagree', '20%'],
      ['2', 'Disagree', '10%'],
      ['3', 'Neither agree nor disagree', '10%'],
      ['4', 'Agree', '20%'],
      ['5', 'Strongly agree', '40%']
    ]

    expected.forEach(([number, label, percentage], index) => {
      expect(items[index].querySelector('.poll-choice__number')).toHaveTextContent(number)
      expect(items[index].querySelector('.poll-choice__label')).toHaveTextContent(label)
      expect(items[index].querySelector('.poll-choice__percentage')).toHaveTextContent(percentage)
      expect(items[index].querySelector('.poll-choice__fill')).toHaveStyle({
        width: percentage
      })
    })
    expect(items[5]).toHaveTextContent('No answer')
    expect(items[5]).toHaveTextContent('9%')
    expect(items[5].querySelector('.poll-choice__number')).not.toBeInTheDocument()
  })

  test('renders the Likert no answer option separately from the scale', () => {
    const { container } = render(<PollResults question={question} />)

    const noAnswerSection = container.querySelector('.poll-likert-result__no-answer')
    expect(noAnswerSection).toBeInTheDocument()
    expect(noAnswerSection).toHaveTextContent('No answer')
    expect(noAnswerSection).toHaveTextContent('9%')
    expect(noAnswerSection).toHaveTextContent('This option is separate from the scale.')
    expect(container.querySelectorAll('.poll-choice--result')).toHaveLength(6)
    expect(container.querySelector('.a4-muted')).toBeInTheDocument()
  })

  test('marks the submitted scale point using the shared checked state', () => {
    const { container } = render(
      <PollResults question={{ ...question, userChoices: [13] }} />
    )

    const selectedItems = container.querySelectorAll('.poll-choice--checked')
    expect(selectedItems).toHaveLength(1)
    expect(selectedItems[0]).toHaveTextContent('Agree')
    expect(selectedItems[0]).toHaveTextContent('Selected')
    expect(selectedItems[0].querySelector('.poll-choice__check-icon')).toBeInTheDocument()
  })

  test('leaves every option unmarked when there is no user choice or only no answer was chosen', () => {
    const { container, rerender } = render(
      <PollResults question={{ ...question, userChoices: [] }} />
    )

    expect(
      container.querySelector('.poll-choice--checked')
    ).not.toBeInTheDocument()

    rerender(<PollResults question={{ ...question, userChoices: [20] }} />)

    const checkedItems = container.querySelectorAll('.poll-choice--checked')
    expect(checkedItems).toHaveLength(1)
    expect(checkedItems[0]).toHaveTextContent('No answer')
    expect(checkedItems[0]).toHaveTextContent('Selected')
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
      container.querySelectorAll('.poll-choice__percentage')
    )
    expect(values).toHaveLength(6)
    values.forEach((value) => expect(value).toHaveTextContent('0%'))
    container.querySelectorAll('.poll-choice__fill').forEach((fill) => {
      expect(fill).toHaveStyle({ width: '0%' })
    })
  })

  test('detects Likert from is_likert when questionType is absent', () => {
    const withoutType = { ...question }
    delete withoutType.questionType
    const { container } = render(
      <PollResults question={{ ...withoutType, userChoices: [] }} />
    )

    expect(container.querySelectorAll('.poll-choice--result')).toHaveLength(6)
    expect(container.querySelectorAll('.poll-choice__number')).toHaveLength(5)
  })
})
