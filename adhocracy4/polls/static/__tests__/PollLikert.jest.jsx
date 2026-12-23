import React from 'react'
import { render, screen, fireEvent } from '@testing-library/react'

import { PollLikert } from '../PollDetail/PollLikert'

const scaleLabels = [
  'Strongly disagree',
  'Disagree',
  'Neither agree nor disagree',
  'Agree',
  'Strongly agree'
]

const question = {
  id: 1,
  label: 'I like this poll',
  help_text: '',
  is_open: false,
  is_likert: true,
  questionType: 'likert',
  multiple_choice: false,
  is_confidential: false,
  is_mandatory: false,
  authenticated: true,
  userChoices: [],
  choices: [
    ...scaleLabels.map((label, index) => ({
      id: 10 + index,
      label,
      is_other_choice: false,
      is_likert_no_answer: false
    })),
    {
      id: 20,
      label: 'No answer',
      is_other_choice: false,
      is_likert_no_answer: true
    }
  ]
}

describe('PollLikert', () => {
  it('renders the statement as the group label and one radio per option', () => {
    const { container } = render(
      <PollLikert
        question={question}
        allowUnregisteredUsers={false}
        onAnswerChange={jest.fn()}
      />
    )

    expect(screen.getByText('I like this poll')).toBeInTheDocument()
    expect(container.querySelectorAll('fieldset')).toHaveLength(1)
    expect(container.querySelectorAll('input[type="radio"]')).toHaveLength(6)
    scaleLabels.forEach((label) => {
      expect(screen.getByLabelText(label)).toBeInTheDocument()
    })
    expect(
      Array.from(container.querySelectorAll('.poll-likert__number')).map(
        (element) => element.textContent
      )
    ).toEqual(['1', '2', '3', '4', '5'])
    expect(
      container.querySelector('.poll-likert__option--no-answer .poll-likert__number')
    ).not.toBeInTheDocument()

    const firstOption = container.querySelector('.poll-likert__option')
    expect(firstOption.children[0]).toHaveClass('poll-likert__input')
    expect(firstOption.children[1]).toHaveClass('poll-likert__number')
    expect(firstOption.children[2]).toHaveClass('poll-likert__label')
  })

  it('shows the no answer option separately from the scale', () => {
    const { container } = render(
      <PollLikert
        question={question}
        allowUnregisteredUsers={false}
        onAnswerChange={jest.fn()}
      />
    )

    const noAnswer = container.querySelector('.poll-likert__no-answer')
    expect(noAnswer).toBeInTheDocument()
    expect(noAnswer).toHaveTextContent('No answer')
    expect(
      screen.getByText('This option is separate from the scale.')
    ).toBeInTheDocument()
  })

  it('calls onAnswerChange with the selected scale point', () => {
    const onAnswerChange = jest.fn()
    render(
      <PollLikert
        question={question}
        allowUnregisteredUsers={false}
        onAnswerChange={onAnswerChange}
      />
    )

    fireEvent.click(screen.getByLabelText('Agree'))
    expect(onAnswerChange).toHaveBeenCalledWith(1, 13, 'single')
  })

  it('shows the selected point', () => {
    render(
      <PollLikert
        question={{ ...question, userChoices: [14] }}
        allowUnregisteredUsers={false}
        onAnswerChange={jest.fn()}
      />
    )

    expect(screen.getByLabelText('Strongly agree')).toBeChecked()
  })

  it('wires the mandatory error to the radios', () => {
    const { container } = render(
      <PollLikert
        question={{ ...question, is_mandatory: true }}
        allowUnregisteredUsers={false}
        onAnswerChange={jest.fn()}
        errors={{ 1: ['Please answer this question to continue.'] }}
      />
    )

    expect(screen.getByRole('alert')).toHaveTextContent(
      'Please answer this question to continue.'
    )
    const radio = container.querySelector('input[type="radio"]')
    expect(radio).toHaveAttribute('aria-required', 'true')
    expect(radio).toHaveAttribute('aria-invalid', 'true')
    expect(radio.getAttribute('aria-describedby')).toContain('id_error-1')
  })

  it('disables the options when the user may not vote', () => {
    const { container } = render(
      <PollLikert
        question={{ ...question, authenticated: false }}
        allowUnregisteredUsers={false}
        onAnswerChange={jest.fn()}
      />
    )

    container.querySelectorAll('input[type="radio"]').forEach((input) => {
      expect(input).toBeDisabled()
    })
  })
})
