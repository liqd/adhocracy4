import React from 'react'
import { render, screen, fireEvent } from '@testing-library/react'

jest.mock('django', () => ({
  gettext: (text) => text,
  pgettext: (context, text) => text,
  ngettext: (number, text) => text + number,
  interpolate: (fmt, data, named) => {
    if (named) {
      return fmt.replace(/%\((\w+)\)s/g, (match, key) => data[key])
    }
    return fmt
  }
}))

import { QuestionEditor } from '../PollDashboard/QuestionEditor'

const question = {
  id: 1,
  key: 'q_1',
  label: 'First question',
  help_text: '',
  multiple_choice: false,
  is_open: false,
  is_confidential: false,
  choices: [
    { id: 10, key: 'c_10', label: 'A', is_other_choice: false },
    { id: 11, key: 'c_11', label: 'B', is_other_choice: false }
  ]
}

const defaults = {
  index: 0,
  total: 3,
  errors: {},
  questionImagesEnabled: false,
  onLabelChange: jest.fn(),
  onHelpTextChange: jest.fn(),
  onConfidentialChange: jest.fn(),
  onTypeChange: jest.fn(),
  onNoAnswerToggle: jest.fn(),
  onConfirmTypeChange: jest.fn(),
  onCancelTypeChange: jest.fn(),
  likertEnabled: true,
  pendingTypeChange: null,
  onImageChange: jest.fn(),
  onAltTextChange: jest.fn(),
  onChoiceLabelChange: jest.fn(),
  onChoiceDelete: jest.fn(),
  onChoiceAppend: jest.fn(),
  onOtherChoiceToggle: jest.fn(),
  onMove: jest.fn()
}

describe('QuestionEditor', () => {
  it('shows the position within the poll without the word "Question"', () => {
    render(<QuestionEditor question={question} {...defaults} index={1} />)
    expect(screen.getByText('2 of 3')).toBeInTheDocument()
    expect(screen.queryByText('Question 2 of 3')).not.toBeInTheDocument()
  })

  it('does not render save and cancel buttons', () => {
    render(<QuestionEditor question={question} {...defaults} />)
    expect(screen.queryByText('Save')).not.toBeInTheDocument()
    expect(screen.queryByText('Cancel')).not.toBeInTheDocument()
  })

  it('renders the question label as a textarea that preserves newlines', () => {
    render(
      <QuestionEditor
        question={{ ...question, label: 'First\nSecond' }}
        {...defaults}
      />
    )
    const questionInput = screen.getByRole('textbox', { name: /Question/ })
    expect(questionInput.tagName).toBe('TEXTAREA')
    expect(questionInput).toHaveValue('First\nSecond')
  })

  it('disables move up on first and move down on last question', () => {
    const { rerender } = render(<QuestionEditor question={question} {...defaults} index={0} total={2} />)
    expect(screen.getByLabelText('Move question up')).toBeDisabled()
    expect(screen.getByLabelText('Move question down')).not.toBeDisabled()

    rerender(<QuestionEditor question={question} {...defaults} index={1} total={2} />)
    expect(screen.getByLabelText('Move question up')).not.toBeDisabled()
    expect(screen.getByLabelText('Move question down')).toBeDisabled()
  })

  it('moves the question up and down', () => {
    const onMove = jest.fn()
    render(<QuestionEditor question={question} {...defaults} index={1} total={3} onMove={onMove} />)
    fireEvent.click(screen.getByLabelText('Move question up'))
    expect(onMove).toHaveBeenLastCalledWith(-1)
    fireEvent.click(screen.getByLabelText('Move question down'))
    expect(onMove).toHaveBeenLastCalledWith(1)
  })

  it('changes the answer type via the segmented control', () => {
    const onTypeChange = jest.fn()
    render(
      <QuestionEditor
        question={question}
        {...defaults}
        onTypeChange={onTypeChange}
      />
    )
    fireEvent.click(screen.getByRole('button', { name: 'Multiple choice' }))
    expect(onTypeChange).toHaveBeenLastCalledWith('multiple')

    fireEvent.click(screen.getByRole('button', { name: 'Single choice' }))
    expect(onTypeChange).toHaveBeenLastCalledWith('single')

    fireEvent.click(screen.getByRole('button', { name: 'Open Text' }))
    expect(onTypeChange).toHaveBeenLastCalledWith('open')

    fireEvent.click(screen.getByRole('button', { name: 'Likert scale' }))
    expect(onTypeChange).toHaveBeenLastCalledWith('likert')
  })

  it('hides the Likert option when the feature is disabled', () => {
    render(
      <QuestionEditor question={question} {...defaults} likertEnabled={false} />
    )
    expect(
      screen.queryByRole('button', { name: 'Likert scale' })
    ).not.toBeInTheDocument()
  })

  it('renders the Likert editor with five labels and no-answer toggle', () => {
    const likertQuestion = {
      ...question,
      questionType: 'likert',
      is_likert: true,
      choices: [
        { id: 10, key: 'c_10', label: 'Strongly disagree', is_likert_no_answer: false },
        { id: 11, key: 'c_11', label: 'Disagree', is_likert_no_answer: false },
        { id: 12, key: 'c_12', label: 'Neither agree nor disagree', is_likert_no_answer: false },
        { id: 13, key: 'c_13', label: 'Agree', is_likert_no_answer: false },
        { id: 14, key: 'c_14', label: 'Strongly agree', is_likert_no_answer: false }
      ]
    }
    const { container } = render(
      <QuestionEditor question={likertQuestion} {...defaults} />
    )

    expect(screen.getByRole('button', { name: 'Likert scale' })).toHaveAttribute(
      'aria-pressed',
      'true'
    )
    expect(screen.getByText('Item 1 · strongest opposition')).toBeInTheDocument()
    expect(screen.getByText('Item 2')).toBeInTheDocument()
    expect(screen.getByText('Item 3 · Neutral')).toBeInTheDocument()
    expect(screen.getByText('Item 4')).toBeInTheDocument()
    expect(screen.getByText('Item 5 · highest level of support')).toBeInTheDocument()
    expect(
      screen.getByRole('textbox', { name: /Item 1 · strongest opposition/ })
    ).toBeRequired()
    expect(
      screen.getByRole('textbox', { name: /Item 5 · highest level of support/ })
    ).toBeRequired()
    expect(
      screen.getByRole('button', { name: 'No answer' }).closest('.poll-management__buttons')
    ).toHaveTextContent('Explanation')
    expect(
      container.querySelector(
        '.poll-management__likert .poll-management__buttons + .poll-management__confidential'
      )
    ).toBeInTheDocument()
    expect(screen.queryByText('Answer option')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'No answer' })).toBeInTheDocument()
    expect(screen.queryByText('Preview')).not.toBeInTheDocument()
    expect(container.querySelector('.poll-management__likert-preview')).not.toBeInTheDocument()
    expect(
      Array.from(container.querySelectorAll('.poll-management__likert-number')).map(
        (element) => element.textContent
      )
    ).toEqual(['1', '2', '3', '4', '5'])
    const clearButtons = screen.getAllByRole('button', { name: 'Clear text' })
    expect(clearButtons).toHaveLength(5)
    fireEvent.click(clearButtons[0])
    expect(defaults.onChoiceLabelChange).toHaveBeenLastCalledWith(0, '')
  })

  it('asks for confirmation before a type change that may delete answers', () => {
    const onConfirmTypeChange = jest.fn()
    const onCancelTypeChange = jest.fn()
    render(
      <QuestionEditor
        question={question}
        {...defaults}
        pendingTypeChange={{ questionKey: question.key, type: 'likert' }}
        onConfirmTypeChange={onConfirmTypeChange}
        onCancelTypeChange={onCancelTypeChange}
      />
    )

    expect(
      screen.getByText(
        'Changing the answer type may delete existing answers to this question.'
      )
    ).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Change answer type' }))
    expect(onConfirmTypeChange).toHaveBeenCalledTimes(1)
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(onCancelTypeChange).toHaveBeenCalledTimes(1)
  })

  it('adds and toggles answer options for multiple choice', () => {
    const onChoiceAppend = jest.fn()
    const onOtherChoiceToggle = jest.fn()
    render(
      <QuestionEditor
        question={{ ...question, multiple_choice: true }}
        {...defaults}
        onChoiceAppend={onChoiceAppend}
        onOtherChoiceToggle={onOtherChoiceToggle}
      />
    )
    fireEvent.click(screen.getByText('Answer option'))
    expect(onChoiceAppend).toHaveBeenCalledTimes(1)
    fireEvent.click(screen.getByText('Open answer'))
    expect(onOtherChoiceToggle).toHaveBeenCalledTimes(1)
  })

  it('shows all answers and allows adding answers for single choice', () => {
    render(<QuestionEditor question={question} {...defaults} />)
    expect(screen.getAllByText(/^Answer #/)).toHaveLength(2)
    expect(screen.getByText('Answer #1')).toBeInTheDocument()
    expect(screen.getByText('Answer #2')).toBeInTheDocument()
    expect(screen.getByText('Answer option')).toBeInTheDocument()
  })

  it('keeps the other (open) answer for single choice', () => {
    render(
      <QuestionEditor
        question={{
          ...question,
          choices: [...question.choices, { id: 12, key: 'c_12', label: 'other', is_other_choice: true }]
        }}
        {...defaults}
      />
    )
    expect(screen.getAllByText(/^Answer #/)).toHaveLength(2)
    expect(screen.getByLabelText('Other')).toBeInTheDocument()
    expect(screen.getByText('Answer option')).toBeInTheDocument()
  })

  it('renders the other answer option as disabled input', () => {
    render(
      <QuestionEditor
        question={{
          ...question,
          choices: [...question.choices, { id: 12, key: 'c_12', label: 'other', is_other_choice: true }]
        }}
        {...defaults}
      />
    )
    const otherInput = screen.getByLabelText('Other')
    expect(otherInput).toBeDisabled()
  })

  it('toggles the explanation field', () => {
    render(<QuestionEditor question={question} {...defaults} />)
    expect(screen.queryByRole('textbox', { name: /Explanation/ })).not.toBeInTheDocument()
    fireEvent.click(screen.getByText('Explanation'))
    const explanationInput = screen.getByRole('textbox', { name: /Explanation/ })
    expect(explanationInput).toBeInTheDocument()
    expect(explanationInput.tagName).toBe('TEXTAREA')
  })

  it('shows explanation when the question already has one', () => {
    render(
      <QuestionEditor
        question={{ ...question, help_text: 'first\nsecond' }}
        {...defaults}
      />
    )
    expect(screen.getByRole('textbox', { name: /Explanation/ })).toHaveValue(
      'first\nsecond'
    )
  })

  it('clears the explanation when the field is removed', () => {
    const onHelpTextChange = jest.fn()
    render(
      <QuestionEditor
        question={{ ...question, help_text: 'because' }}
        {...defaults}
        onHelpTextChange={onHelpTextChange}
      />
    )

    fireEvent.click(screen.getByRole('button', { name: 'Explanation' }))
    expect(onHelpTextChange).toHaveBeenCalledWith('')
  })

  it('hides answer options but keeps the answer type for open questions', () => {
    render(
      <QuestionEditor question={{ ...question, is_open: true, choices: [] }} {...defaults} />
    )
    expect(screen.queryByText('Answer option')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Open Text' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'Multiple choice' })).toHaveAttribute('aria-pressed', 'false')
    expect(screen.getByText('Explanation')).toBeInTheDocument()
  })
})
