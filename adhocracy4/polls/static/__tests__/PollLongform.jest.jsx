import React from 'react'
import { render, screen, fireEvent } from '@testing-library/react'

jest.mock('django', () => ({
  gettext: (text) => text,
  pgettext: (context, text) => text,
  ngettext: (singular, plural, count) => count === 1 ? singular : plural,
  interpolate: (fmt, data, named) => {
    if (named) {
      return fmt.replace(/%\((\w+)\)s/g, (match, key) => data[key])
    }
    return fmt
  }
}))

import PollLongform from '../PollDetail/PollLongform'

describe('PollLongform', () => {
  const choiceQuestion = {
    id: 1,
    label: 'Favorite color',
    is_open: false,
    multiple_choice: false,
    is_confidential: false,
    authenticated: true,
    choices: [
      { id: 10, label: 'Red', is_other_choice: false },
      { id: 11, label: 'Blue', is_other_choice: false }
    ]
  }

  const openQuestion = {
    id: 2,
    label: 'Your thoughts',
    is_open: true,
    authenticated: true,
    multiple_choice: false,
    choices: [],
    answers: [],
    userAnswer: null
  }

  const baseProps = {
    questions: [choiceQuestion, openQuestion],
    answers: {},
    allowUnregisteredUsers: false,
    questionImagesEnabled: false,
    errors: {},
    useTermsOfUse: false,
    agreedTermsOfUse: false,
    orgTermsUrl: '',
    checkedTermsOfUse: false,
    showCaptcha: false,
    captcha: '',
    onSetCheckedTerms: jest.fn(),
    onAnswerChange: jest.fn(),
    onSubmit: jest.fn(),
    isLoading: false
  }

  it('renders all questions without a progress bar', () => {
    render(<PollLongform {...baseProps} />)

    expect(screen.getByText('Favorite color')).toBeInTheDocument()
    expect(screen.getByText('Your thoughts')).toBeInTheDocument()
    expect(screen.queryByRole('progressbar')).not.toBeInTheDocument()
  })

  it('forwards the answer of every question', () => {
    const onAnswerChange = jest.fn()
    render(<PollLongform {...baseProps} onAnswerChange={onAnswerChange} />)

    fireEvent.click(screen.getByLabelText('Red'))
    expect(onAnswerChange).toHaveBeenCalledWith(1, { choices: [10] })

    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'My answer' } })
    expect(onAnswerChange).toHaveBeenCalledWith(2, { open_answer: 'My answer' })
  })

  it('submits all answers at once', () => {
    const onSubmit = jest.fn()
    render(<PollLongform {...baseProps} onSubmit={onSubmit} />)

    fireEvent.click(screen.getByRole('button', { name: 'Submit All' }))
    expect(onSubmit).toHaveBeenCalledTimes(1)
  })

  it('keeps submitting clickable until validation rejects unanswered mandatory questions', () => {
    const onSubmit = jest.fn()
    render(
      <PollLongform
        {...baseProps}
        questions={[{ ...choiceQuestion, is_mandatory: true }, openQuestion]}
        onSubmit={onSubmit}
      />
    )

    const submit = screen.getByRole('button', { name: 'Submit All' })
    expect(submit).not.toBeDisabled()
    fireEvent.click(submit)
    expect(onSubmit).toHaveBeenCalledTimes(1)
  })

  it('disables submitting until the terms of use are accepted', () => {
    render(<PollLongform {...baseProps} useTermsOfUse />)

    const submit = screen.getByRole('button', { name: 'Submit All' })
    expect(submit).toBeDisabled()
    expect(screen.getByRole('checkbox')).toBeInTheDocument()
  })

  it('disables submitting until the captcha is solved', () => {
    render(<PollLongform {...baseProps} showCaptcha />)

    expect(screen.getByRole('button', { name: 'Submit All' })).toBeDisabled()
  })

  it('keeps the inputs read-only while submitting', () => {
    render(<PollLongform {...baseProps} isLoading />)

    expect(screen.getByLabelText('Red')).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Submitting...' })).toBeDisabled()
  })

  it('scrolls to and focuses the first error after every submit attempt', () => {
    const scrollIntoView = jest.fn()
    Element.prototype.scrollIntoView = scrollIntoView
    const onSubmit = jest.fn()
    const errorProps = {
      ...baseProps,
      errors: { 1: ['Please answer this question to continue.'] },
      onSubmit
    }

    const { rerender } = render(<PollLongform {...baseProps} onSubmit={onSubmit} />)
    fireEvent.click(screen.getByRole('button', { name: 'Submit All' }))
    rerender(<PollLongform {...errorProps} />)

    expect(scrollIntoView).toHaveBeenCalledTimes(1)
    expect(document.activeElement).toBe(screen.getByLabelText('Red'))

    fireEvent.click(screen.getByRole('button', { name: 'Submit All' }))
    expect(scrollIntoView).toHaveBeenCalledTimes(2)
  })

  it('scrolls to the first errored question in question order', () => {
    const scrollIntoView = jest.fn()
    Element.prototype.scrollIntoView = scrollIntoView
    const firstQuestion = { ...choiceQuestion, id: 20, label: 'First question' }
    const secondQuestion = { ...openQuestion, id: 10, label: 'Second question' }
    const errorProps = {
      ...baseProps,
      questions: [firstQuestion, secondQuestion],
      errors: { 10: ['Required'], 20: ['Required'] }
    }

    const { rerender } = render(
      <PollLongform {...baseProps} questions={errorProps.questions} />
    )
    fireEvent.click(screen.getByRole('button', { name: 'Submit All' }))
    rerender(<PollLongform {...errorProps} />)

    expect(scrollIntoView).toHaveBeenCalledTimes(1)
    expect(document.activeElement).toBe(screen.getByLabelText('Red'))
  })

  it('waits for pending validation before focusing the first error', () => {
    const scrollIntoView = jest.fn()
    Element.prototype.scrollIntoView = scrollIntoView
    const props = { ...baseProps }

    const { rerender } = render(<PollLongform {...props} />)
    fireEvent.click(screen.getByRole('button', { name: 'Submit All' }))
    rerender(<PollLongform {...props} isLoading />)
    expect(scrollIntoView).not.toHaveBeenCalled()

    rerender(<PollLongform {...props} errors={{ 1: ['Required'] }} />)
    expect(scrollIntoView).toHaveBeenCalledTimes(1)
    expect(document.activeElement).toBe(screen.getByLabelText('Red'))
  })
})
