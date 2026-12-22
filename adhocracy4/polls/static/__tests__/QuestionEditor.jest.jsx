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
  is_mandatory: false,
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
  onMandatoryChange: jest.fn(),
  onMultipleChoiceChange: jest.fn(),
  onOpenChange: jest.fn(),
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
    const onMultipleChoiceChange = jest.fn()
    const onOpenChange = jest.fn()
    render(
      <QuestionEditor
        question={question}
        {...defaults}
        onMultipleChoiceChange={onMultipleChoiceChange}
        onOpenChange={onOpenChange}
      />
    )
    fireEvent.click(screen.getByRole('button', { name: 'Multiple choice' }))
    expect(onOpenChange).toHaveBeenCalledWith(false)
    expect(onMultipleChoiceChange).toHaveBeenCalledWith(true)

    fireEvent.click(screen.getByRole('button', { name: 'Single choice' }))
    expect(onMultipleChoiceChange).toHaveBeenCalledWith(false)

    fireEvent.click(screen.getByRole('button', { name: 'Open Text' }))
    expect(onOpenChange).toHaveBeenCalledWith(true)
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
    expect(screen.getByRole('textbox', { name: /Explanation/ })).toBeInTheDocument()
  })

  it('shows explanation when the question already has one', () => {
    render(
      <QuestionEditor question={{ ...question, help_text: 'because' }} {...defaults} />
    )
    expect(screen.getByRole('textbox', { name: /Explanation/ })).toHaveValue('because')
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

  it('renders an unchecked mandatory checkbox by default', () => {
    render(<QuestionEditor question={question} {...defaults} />)
    expect(screen.getByRole('checkbox', { name: 'Mandatory question' })).not.toBeChecked()
  })

  it('shows the mandatory checkbox as checked for mandatory questions', () => {
    render(<QuestionEditor question={{ ...question, is_mandatory: true }} {...defaults} />)
    expect(screen.getByRole('checkbox', { name: 'Mandatory question' })).toBeChecked()
  })

  it('shows the mandatory explanation linked to the checkbox', () => {
    render(<QuestionEditor question={question} {...defaults} />)
    const checkbox = screen.getByRole('checkbox', { name: 'Mandatory question' })
    const help = screen.getByText('Participants must answer this question before submitting.')
    expect(help).toHaveAttribute('id', 'id_help-q_1-is_mandatory')
    expect(checkbox.getAttribute('aria-describedby')).toContain('id_help-q_1-is_mandatory')
  })

  it('renders the confidential checkbox at the bottom after the explanation', () => {
    render(
      <QuestionEditor
        question={{ ...question, help_text: 'because' }}
        {...defaults}
      />
    )
    const explanation = screen.getByRole('textbox', { name: /Explanation/ })
    const confidential = screen.getByRole('checkbox', { name: 'Do not display answers publicly' })
    expect(
      explanation.compareDocumentPosition(confidential) & Node.DOCUMENT_POSITION_FOLLOWING
    ).toBeTruthy()
  })

  it('shows the backend error at the mandatory checkbox', () => {
    render(
      <QuestionEditor
        question={{ ...question, is_mandatory: true }}
        {...defaults}
        errors={{ is_mandatory: ['A mandatory question needs at least one answer option.'] }}
      />
    )
    const checkbox = screen.getByRole('checkbox', { name: 'Mandatory question' })
    expect(checkbox).toHaveAttribute('aria-invalid', 'true')
    expect(checkbox.getAttribute('aria-describedby')).toContain('id_error-mandatory-q_1')
    expect(screen.getByRole('alert')).toHaveTextContent('A mandatory question needs at least one answer option.')
  })

  it('toggles the mandatory setting for all answer types', () => {
    const onMandatoryChange = jest.fn()
    const { rerender } = render(
      <QuestionEditor question={question} {...defaults} onMandatoryChange={onMandatoryChange} />
    )
    fireEvent.click(screen.getByRole('checkbox', { name: 'Mandatory question' }))
    expect(onMandatoryChange).toHaveBeenLastCalledWith(true)

    rerender(
      <QuestionEditor
        question={{ ...question, multiple_choice: true }}
        {...defaults}
        onMandatoryChange={onMandatoryChange}
      />
    )
    fireEvent.click(screen.getByRole('checkbox', { name: 'Mandatory question' }))
    expect(onMandatoryChange).toHaveBeenLastCalledWith(true)

    rerender(
      <QuestionEditor
        question={{ ...question, is_open: true, choices: [] }}
        {...defaults}
        onMandatoryChange={onMandatoryChange}
      />
    )
    fireEvent.click(screen.getByRole('checkbox', { name: 'Mandatory question' }))
    expect(onMandatoryChange).toHaveBeenCalledTimes(3)
    expect(onMandatoryChange).toHaveBeenLastCalledWith(true)
  })
})
