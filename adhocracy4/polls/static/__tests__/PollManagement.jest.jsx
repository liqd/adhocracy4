import React from 'react'
import { render, screen, fireEvent, waitFor, act } from '@testing-library/react'

let mockPollData = null
let mockSavedData = null
let mockChangeResponse = { questions: [] }
let mockChangeFails = false
let mockChangePending = false
let mockLastChangeDeferred = null

const mockMakeDeferred = (result, fails, failArg, pending = false) => {
  let doneCallback = null
  let failCallback = null
  return {
    done (cb) {
      doneCallback = cb
      if (!pending && !fails) cb(result)
      return this
    },
    fail (cb) {
      failCallback = cb
      if (!pending && fails) cb(failArg)
      return this
    },
    resolve (data) {
      if (doneCallback) doneCallback(data)
    },
    reject (arg) {
      if (failCallback) failCallback(arg)
    }
  }
}

jest.mock('../../../static/api', () => ({
  __esModule: true,
  default: {
    poll: {
      get: jest.fn(() => mockMakeDeferred(mockPollData, false)),
      change: jest.fn(() => {
        mockLastChangeDeferred = mockMakeDeferred(
          mockSavedData,
          mockChangeFails,
          { responseText: JSON.stringify(mockChangeResponse) },
          mockChangePending
        )
        return mockLastChangeDeferred
      })
    }
  }
}))

jest.mock('../../../../adhocracy4/dashboard/assets/dashboard', () => ({
  updateDashboard: jest.fn()
}))

import api from '../../../static/api'
import { PollManagement } from '../PollDashboard/PollManagement'
import { resetLocalKeys } from '../PollDashboard/utils'

const choiceQuestion = {
  id: 1,
  label: 'First question',
  help_text: '',
  multiple_choice: false,
  is_open: false,
  is_confidential: false,
  choices: [
    { id: 10, label: 'A', is_other_choice: false },
    { id: 11, label: 'B', is_other_choice: false }
  ],
  userChoices: [],
  answers: [],
  image_url: null,
  totalVoteCount: 0
}

const openQuestion = {
  id: 2,
  label: 'Second question',
  help_text: 'an explanation',
  multiple_choice: false,
  is_open: true,
  is_confidential: false,
  choices: [],
  userChoices: [],
  answers: [],
  image_url: null
}

const persistedLikertQuestion = {
  id: 5,
  label: 'Likert question',
  help_text: '',
  questionType: 'likert',
  is_likert: true,
  is_open: false,
  multiple_choice: false,
  is_confidential: false,
  totalVoteCount: 2,
  hasResponses: true,
  choices: ['A', 'B', 'C', 'D', 'E'].map((label, index) => ({
    id: 50 + index,
    label,
    is_other_choice: false,
    is_likert_no_answer: false
  })),
  userChoices: [],
  answers: [],
  image_url: null
}

describe('PollManagement', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    resetLocalKeys()
    mockChangeFails = false
    mockChangePending = false
    mockLastChangeDeferred = null
    mockPollData = {
      allow_unregistered_users: false,
      hide_results_until_finished: false,
      presentation_mode: 'multistep',
      questions: [choiceQuestion, openQuestion]
    }
    mockSavedData = {
      allow_unregistered_users: false,
      hide_results_until_finished: false,
      presentation_mode: 'multistep',
      questions: [choiceQuestion, openQuestion]
    }
    mockChangeResponse = { questions: [{ label: ['Please provide a question.'] }, {}] }
  })

  const renderManagement = (props = {}) => render(
    <PollManagement
      pollId={1}
      enableUnregisteredUsers
      questionImagesEnabled={false}
      {...props}
    />
  )

  it('renders the questions as a collapsed list', async () => {
    renderManagement()
    expect(await screen.findByText('First question')).toBeInTheDocument()
    expect(screen.getByText('Second question')).toBeInTheDocument()
    expect(screen.getByText('01')).toBeInTheDocument()
    expect(screen.getByText('02')).toBeInTheDocument()
    // collapsed: no editor fields visible
    expect(screen.queryByLabelText('Move question up')).not.toBeInTheDocument()
  })

  it('expands a question when clicked and collapses on a second click', async () => {
    const { container } = renderManagement()
    fireEvent.click(await screen.findByText('First question'))
    expect(screen.getByLabelText('Move question up')).toBeInTheDocument()

    const textarea = screen.getByRole('textbox', { name: /Question/ })
    fireEvent.change(textarea, { target: { value: 'Edited' } })

    fireEvent.click(container.querySelector('.poll-management__summary'))
    expect(screen.queryByLabelText('Move question up')).not.toBeInTheDocument()
    // edits are kept in the local state
    expect(screen.getByText('Edited')).toBeInTheDocument()
  })

  it('warns about unsaved changes when leaving the page', async () => {
    renderManagement()
    fireEvent.click(await screen.findByText('First question'))

    const cleanUnload = new Event('beforeunload', { cancelable: true })
    window.dispatchEvent(cleanUnload)
    expect(cleanUnload.defaultPrevented).toBe(false)

    fireEvent.change(screen.getByRole('textbox', { name: /Question/ }), { target: { value: 'Edited' } })

    const dirtyUnload = new Event('beforeunload', { cancelable: true })
    window.dispatchEvent(dirtyUnload)
    expect(dirtyUnload.defaultPrevented).toBe(true)
  })

  it('keeps edits local until the poll is saved', async () => {
    renderManagement()
    fireEvent.click(await screen.findByText('First question'))
    fireEvent.change(screen.getByRole('textbox', { name: /Question/ }), { target: { value: 'Edited' } })

    expect(api.poll.change).not.toHaveBeenCalled()
  })

  it('moves the question within the survey with the arrow controls', async () => {
    const { container } = renderManagement()
    fireEvent.click(await screen.findByText('First question'))
    fireEvent.click(screen.getByLabelText('Move question down'))

    const labels = Array.from(container.querySelectorAll('.poll-management__label')).map((el) => el.textContent)
    expect(labels[0]).toBe('Second question')
    expect(labels[1]).toBe('First question')
  })

  it('switches a choice question to an open question and back', async () => {
    renderManagement()
    fireEvent.click(await screen.findByText('First question'))

    // switch to open text: choices are removed
    fireEvent.click(screen.getByRole('button', { name: 'Open Text' }))
    expect(screen.queryByText('Answer option')).not.toBeInTheDocument()

    // switch back to single choice: two empty answers are seeded
    fireEvent.click(screen.getByRole('button', { name: 'Single choice' }))
    expect(screen.getByText('Answer option')).toBeInTheDocument()
    expect(screen.getAllByText(/^Answer #/)).toHaveLength(2)

    // switching to multiple choice keeps the answers
    fireEvent.click(screen.getAllByRole('button', { name: 'Multiple choice' })
      .find((button) => button.classList.contains('poll-management__answer-type-btn')))
    expect(screen.getByText('Answer option')).toBeInTheDocument()
    expect(screen.getAllByText(/^Answer #/)).toHaveLength(2)
  })

  it('adds a new open question and expands it', async () => {
    const { container } = renderManagement()
    await screen.findByText('First question')
    // the "New question" button is rendered above the list and in the footer
    fireEvent.click(screen.getAllByText('New question')[0])
    fireEvent.click(screen.getAllByText('Open question')[0])

    expect(screen.getByLabelText('Move question up')).toBeInTheDocument()
    expect(container.querySelectorAll('.poll-management__list-item')).toHaveLength(3)
  })

  it('adds a new multiple choice question and marks it as multiple choice', async () => {
    const { container } = renderManagement()
    await screen.findByText('First question')
    fireEvent.click(screen.getAllByText('New question')[0])
    fireEvent.click(screen.getAllByRole('button', { name: 'Multiple choice' })[0])

    const types = Array.from(container.querySelectorAll('.poll-management__type')).map((el) => el.textContent)
    expect(types[types.length - 1]).toBe('Multiple choice')
    expect(container.querySelectorAll('.poll-management__list-item')).toHaveLength(3)
  })

  it('deletes a question after confirming', async () => {
    renderManagement()
    await screen.findByText('First question')
    fireEvent.click(screen.getAllByLabelText('Delete question')[0])
    // first click only asks for confirmation
    expect(screen.getByText('First question')).toBeInTheDocument()
    fireEvent.click(screen.getByLabelText('Confirm delete'))

    expect(screen.queryByText('First question')).not.toBeInTheDocument()
    expect(screen.getByText('01')).toBeInTheDocument()
    expect(screen.getByText('Second question')).toBeInTheDocument()
  })

  it('sends the full payload on save and strips read-only fields', async () => {
    renderManagement()
    await screen.findByText('First question')
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(api.poll.change).toHaveBeenCalledTimes(1)
    const [payload, pollId] = api.poll.change.mock.calls[0]
    expect(pollId).toBe(1)
    expect(payload.allow_unregistered_users).toBe(false)
    expect(payload.hide_results_until_finished).toBe(false)
    expect(payload.presentation_mode).toBe('multistep')
    expect(payload.questions).toHaveLength(2)
    expect(payload.questions[0]).toEqual({
      id: 1,
      label: 'First question',
      help_text: '',
      multiple_choice: false,
      is_open: false,
      is_confidential: false,
      choices: [
        { id: 10, label: 'A', is_other_choice: false },
        { id: 11, label: 'B', is_other_choice: false }
      ],
      image_alt_text: ''
    })
    expect(payload.questions[0].userChoices).toBeUndefined()
    expect(payload.questions[0].answers).toBeUndefined()
    expect(payload.questions[0].image_url).toBeUndefined()
  })

  it('shows an alert and expands the question with errors on failed save', async () => {
    mockChangeFails = true
    renderManagement()
    await screen.findByText('First question')
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(document.querySelector('#alert')).toHaveTextContent('Please provide a question.')
    })
    expect(screen.getByLabelText('Move question up')).toBeInTheDocument()
  })

  it('clears only the edited field error, keeping the others visible', async () => {
    mockChangeFails = true
    mockChangeResponse = {
      questions: [{ label: ['Please provide a question.'], help_text: ['Please explain.'] }, {}]
    }
    renderManagement()
    await screen.findByText('First question')
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    await screen.findByText('Please provide a question.')

    // reveal and edit the explanation field only
    fireEvent.click(screen.getByText('Explanation'))
    fireEvent.change(screen.getByRole('textbox', { name: /Explanation/ }), {
      target: { value: 'Because' }
    })

    expect(screen.queryByText('Please explain.')).not.toBeInTheDocument()
    expect(screen.getByText('Please provide a question.')).toBeInTheDocument()
  })

  it('toggles the unregistered users option', async () => {
    renderManagement()
    const checkbox = await screen.findByLabelText('Allow unregistered users to vote')
    fireEvent.click(checkbox)
    expect(checkbox).toBeChecked()
  })

  it('saves the chosen presentation mode', async () => {
    renderManagement()
    await screen.findByText('First question')

    const multistep = screen.getByLabelText('Answer in multiple steps')
    expect(multistep).toBeChecked()

    fireEvent.click(multistep)
    expect(multistep).not.toBeChecked()

    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    const [payload] = api.poll.change.mock.calls[0]
    expect(payload.presentation_mode).toBe('longform')
  })

  it('collapses an expanded question when its row is clicked again', async () => {
    const { container } = renderManagement()
    fireEvent.click(await screen.findByText('First question'))
    expect(screen.getByLabelText('Move question up')).toBeInTheDocument()

    fireEvent.click(container.querySelector('.poll-management__summary'))
    expect(screen.queryByLabelText('Move question up')).not.toBeInTheDocument()
  })

  it('reorders questions via drag and drop', async () => {
    const { container } = renderManagement()
    await screen.findByText('First question')

    const items = container.querySelectorAll('.poll-management__item')
    expect(items).toHaveLength(2)

    fireEvent.dragStart(items[0])
    fireEvent.dragEnter(items[1])
    fireEvent.dragOver(items[1])
    fireEvent.drop(items[1])
    fireEvent.dragEnd(items[0])

    expect(screen.getByText('01')).toBeInTheDocument()
    // after the drop the second question is first in the list
    const labels = Array.from(container.querySelectorAll('.poll-management__label')).map((el) => el.textContent)
    expect(labels[0]).toBe('Second question')
  })

  it('reorders questions via the drag handle on touch devices', async () => {
    // jsdom does not implement PointerEvent; testing-library needs one that
    // carries clientX/clientY and pointerType for React's pointer handlers.
    class PointerEventPolyfill extends MouseEvent {
      constructor (type, params = {}) {
        super(type, params)
        this.pointerType = params.pointerType || ''
        this.pointerId = params.pointerId ?? 0
      }
    }
    window.PointerEvent = PointerEventPolyfill

    const { container } = renderManagement()
    await screen.findByText('First question')

    const listItems = container.querySelectorAll('.poll-management__list-item')
    const first = listItems[0]
    const second = listItems[1]
    const handle = first.querySelector('.poll-management__drag-handle')
    const list = container.querySelector('.poll-management__list')

    // jsdom lacks pointer capture and hit testing
    Element.prototype.setPointerCapture = jest.fn()
    Element.prototype.releasePointerCapture = jest.fn()
    Element.prototype.hasPointerCapture = jest.fn(() => true)
    document.elementFromPoint = jest.fn((_x, y) => (
      y < 50 ? first : second
    ))

    fireEvent.pointerDown(handle, { pointerType: 'touch', clientX: 10, clientY: 10 })
    fireEvent.pointerMove(list, { pointerId: 1, clientX: 10, clientY: 60 })
    fireEvent.pointerUp(list, { pointerId: 1, clientX: 10, clientY: 60 })

    const labels = Array.from(container.querySelectorAll('.poll-management__label')).map((el) => el.textContent)
    expect(labels[0]).toBe('Second question')
    expect(labels[1]).toBe('First question')
  })

  it('does not reorder when the touch gesture is canceled', async () => {
    class PointerEventPolyfill extends MouseEvent {
      constructor (type, params = {}) {
        super(type, params)
        this.pointerType = params.pointerType || ''
        this.pointerId = params.pointerId ?? 0
      }
    }
    window.PointerEvent = PointerEventPolyfill

    const { container } = renderManagement()
    await screen.findByText('First question')

    const listItems = container.querySelectorAll('.poll-management__list-item')
    const first = listItems[0]
    const second = listItems[1]
    const handle = first.querySelector('.poll-management__drag-handle')
    const list = container.querySelector('.poll-management__list')

    Element.prototype.setPointerCapture = jest.fn()
    Element.prototype.releasePointerCapture = jest.fn()
    Element.prototype.hasPointerCapture = jest.fn(() => true)
    document.elementFromPoint = jest.fn((_x, y) => (
      y < 50 ? first : second
    ))

    fireEvent.pointerDown(handle, { pointerType: 'touch', clientX: 10, clientY: 10 })
    fireEvent.pointerMove(list, { pointerId: 1, clientX: 10, clientY: 60 })
    fireEvent.pointerCancel(list, { pointerId: 1, clientX: 10, clientY: 60 })

    const labels = Array.from(container.querySelectorAll('.poll-management__label')).map((el) => el.textContent)
    expect(labels[0]).toBe('First question')
    expect(labels[1]).toBe('Second question')
  })

  it('does not delete the last remaining question', async () => {
    mockPollData = {
      allow_unregistered_users: false,
      hide_results_until_finished: false,
      questions: [choiceQuestion]
    }
    const { container } = renderManagement()
    await screen.findByText('First question')

    fireEvent.click(screen.getByLabelText('Delete question'))
    fireEvent.click(screen.getByLabelText('Confirm delete'))

    expect(container.querySelectorAll('.poll-management__list-item')).toHaveLength(1)
    expect(screen.getByText('First question')).toBeInTheDocument()
  })

  it('hides the editor and offers a retry when loading fails', async () => {
    api.poll.get.mockImplementationOnce(() => mockMakeDeferred(null, true, null))
    renderManagement()

    expect(await screen.findByText('The poll could not be loaded. Please try again.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Save' })).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Retry' }))

    expect(await screen.findByText('First question')).toBeInTheDocument()
    expect(api.poll.get).toHaveBeenCalledTimes(2)
  })

  it('keeps edits made while a save is pending', async () => {
    mockChangePending = true
    renderManagement()
    fireEvent.click(await screen.findByText('First question'))

    const textarea = screen.getByRole('textbox', { name: /Question/ })
    fireEvent.change(textarea, { target: { value: 'Before save' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    expect(api.poll.change).toHaveBeenCalledTimes(1)

    fireEvent.change(textarea, { target: { value: 'Edited while saving' } })
    await act(async () => {
      mockLastChangeDeferred.resolve(mockSavedData)
    })

    expect(screen.getByRole('textbox', { name: /Question/ })).toHaveValue('Edited while saving')

    const unload = new Event('beforeunload', { cancelable: true })
    window.dispatchEvent(unload)
    expect(unload.defaultPrevented).toBe(true)
  })

  it('adds a Likert question with five default labels', async () => {
    const { container } = renderManagement({ likertEnabled: true })
    await screen.findByText('First question')
    fireEvent.click(screen.getAllByText('New question')[0])
    fireEvent.click(screen.getAllByText('Likert scale')[0])

    expect(container.querySelectorAll('.poll-management__list-item')).toHaveLength(3)
    expect(
      screen
        .getAllByRole('button', { name: 'Likert scale' })
        .find((button) => button.classList.contains('poll-management__answer-type-btn'))
    ).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getAllByText(/^Item %\(number\)s/)).toHaveLength(5)

    fireEvent.change(screen.getByRole('textbox', { name: /Question/ }), {
      target: { value: 'Likert question' }
    })
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    const [payload] = api.poll.change.mock.calls[0]
    const likert = payload.questions[2]
    expect(likert.questionType).toBe('likert')
    expect(likert.is_likert).toBe(true)
    expect(likert.choices).toHaveLength(5)
    expect(likert.choices.map((choice) => choice.label)).toEqual([
      'Strongly disagree',
      'Disagree',
      'Neither agree nor disagree',
      'Agree',
      'Strongly agree'
    ])
    expect(likert.choices.every((choice) => choice.is_likert_no_answer === false)).toBe(true)
  })

  it('adds and removes the no answer option for Likert questions', async () => {
    renderManagement({ likertEnabled: true })
    await screen.findByText('First question')
    fireEvent.click(screen.getAllByText('New question')[0])
    fireEvent.click(screen.getAllByText('Likert scale')[0])

    fireEvent.click(screen.getByRole('button', { name: 'No answer' }))
    expect(screen.getByRole('button', { name: 'No answer' })).toHaveAttribute(
      'aria-pressed',
      'true'
    )

    fireEvent.change(screen.getByRole('textbox', { name: /Question/ }), {
      target: { value: 'Likert question' }
    })
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    const [payload] = api.poll.change.mock.calls[0]
    const likert = payload.questions[2]
    expect(likert.choices).toHaveLength(6)
    expect(likert.choices[5].is_likert_no_answer).toBe(true)
  })

  it('warns before switching a question with answers to Likert', async () => {
    mockPollData = {
      ...mockPollData,
      questions: [{ ...choiceQuestion, totalVoteCount: 2 }, openQuestion]
    }
    renderManagement({ likertEnabled: true })
    fireEvent.click(await screen.findByText('First question'))
    const likertTypeButton = screen
      .getAllByRole('button', { name: 'Likert scale' })
      .find((button) => button.classList.contains('poll-management__answer-type-btn'))
    fireEvent.click(likertTypeButton)

    expect(
      screen.getByText(
        'Changing the answer type may delete existing answers to this question.'
      )
    ).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Change answer type' }))
    expect(screen.getAllByText(/^Item %\(number\)s/)).toHaveLength(5)
  })

  it('does not offer the Likert option when the feature is disabled', async () => {
    renderManagement()
    await screen.findByText('First question')
    fireEvent.click(screen.getAllByText('New question')[0])
    expect(screen.queryByText('Likert scale')).not.toBeInTheDocument()

    fireEvent.click(screen.getByText('First question'))
    expect(
      screen.queryByRole('button', { name: 'Likert scale' })
    ).not.toBeInTheDocument()
  })

  it('warns about type changes when counts are hidden but responses exist', async () => {
    mockPollData = {
      ...mockPollData,
      questions: [
        { ...choiceQuestion, totalVoteCount: 0, totalAnswerCount: 0, hasResponses: true },
        openQuestion
      ]
    }
    renderManagement({ likertEnabled: true })
    fireEvent.click(await screen.findByText('First question'))
    const likertTypeButton = screen
      .getAllByRole('button', { name: 'Likert scale' })
      .find((button) => button.classList.contains('poll-management__answer-type-btn'))
    fireEvent.click(likertTypeButton)

    expect(
      screen.getByText(
        'Changing the answer type may delete existing answers to this question.'
      )
    ).toBeInTheDocument()
  })

  it('sends reset_answers after confirming a type change with responses', async () => {
    mockPollData = {
      ...mockPollData,
      questions: [{ ...choiceQuestion, totalVoteCount: 2 }, openQuestion]
    }
    renderManagement({ likertEnabled: true })
    fireEvent.click(await screen.findByText('First question'))
    const likertTypeButton = screen
      .getAllByRole('button', { name: 'Likert scale' })
      .find((button) => button.classList.contains('poll-management__answer-type-btn'))
    fireEvent.click(likertTypeButton)
    fireEvent.click(screen.getByRole('button', { name: 'Change answer type' }))

    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    const [payload] = api.poll.change.mock.calls[0]
    expect(payload.questions[0].questionType).toBe('likert')
    expect(payload.questions[0].is_open).toBe(false)
    expect(payload.questions[0].multiple_choice).toBe(false)
    expect(payload.questions[0].reset_answers).toBe(true)
  })

  it('restores the saved no-answer choice when the option is re-enabled', async () => {
    const likertQuestion = {
      id: 5,
      label: 'Likert question',
      help_text: '',
      questionType: 'likert',
      is_likert: true,
      is_open: false,
      multiple_choice: false,
      is_confidential: false,
      totalVoteCount: 0,
      choices: [
        ...['A', 'B', 'C', 'D', 'E'].map((label, index) => ({
          id: 50 + index,
          label,
          is_other_choice: false,
          is_likert_no_answer: false
        })),
        {
          id: 60,
          label: 'No answer',
          is_other_choice: false,
          is_likert_no_answer: true
        }
      ],
      userChoices: [],
      answers: [],
      image_url: null
    }
    mockPollData = { ...mockPollData, questions: [likertQuestion] }
    mockSavedData = { ...mockSavedData, questions: [likertQuestion] }

    renderManagement({ likertEnabled: true })
    fireEvent.click(await screen.findByText('Likert question'))
    fireEvent.click(screen.getByRole('button', { name: 'No answer' }))
    fireEvent.click(screen.getByRole('button', { name: 'No answer' }))
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    const [payload] = api.poll.change.mock.calls[0]
    const noAnswer = payload.questions[0].choices.find(
      (choice) => choice.is_likert_no_answer
    )
    expect(noAnswer.id).toBe(60)
  })

  it('asks for confirmation before removing an answered Likert no-answer option', async () => {
    const likertQuestion = {
      ...persistedLikertQuestion,
      choices: [
        ...persistedLikertQuestion.choices,
        {
          id: 60,
          label: 'No answer',
          is_other_choice: false,
          is_likert_no_answer: true
        }
      ]
    }
    mockPollData = { ...mockPollData, questions: [likertQuestion] }
    mockSavedData = { ...mockSavedData, questions: [likertQuestion] }

    renderManagement({ likertEnabled: true })
    fireEvent.click(await screen.findByText('Likert question'))
    const noAnswerButton = screen.getByRole('button', { name: 'No answer' })
    expect(noAnswerButton).toHaveAttribute('aria-pressed', 'true')

    fireEvent.click(noAnswerButton)
    expect(
      screen.getByText('Removing this answer option will delete existing answers.')
    ).toBeInTheDocument()
    expect(noAnswerButton).toHaveAttribute('aria-pressed', 'true')

    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(
      screen.queryByText('Removing this answer option will delete existing answers.')
    ).not.toBeInTheDocument()
    expect(noAnswerButton).toHaveAttribute('aria-pressed', 'true')

    fireEvent.click(noAnswerButton)
    fireEvent.click(screen.getByRole('button', { name: 'Remove answer option' }))
    expect(noAnswerButton).toHaveAttribute('aria-pressed', 'false')

    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    const [payload] = api.poll.change.mock.calls[0]
    expect(payload.questions[0].reset_answers).toBe(true)
    expect(
      payload.questions[0].choices.some((choice) => choice.is_likert_no_answer)
    ).toBe(false)
    expect(payload.questions[0].choices).toHaveLength(5)
  })

  it('asks for reset confirmation when the server rejects an answered option removal', async () => {
    const likertQuestion = {
      ...persistedLikertQuestion,
      totalVoteCount: 0,
      hasResponses: false,
      choices: [
        ...persistedLikertQuestion.choices,
        {
          id: 60,
          label: 'No answer',
          is_other_choice: false,
          is_likert_no_answer: true
        }
      ]
    }
    mockPollData = { ...mockPollData, questions: [likertQuestion] }
    api.poll.change.mockImplementationOnce(() => mockMakeDeferred(
      null,
      true,
      {
        status: 400,
        responseText: JSON.stringify({
          questions: [
            {
              reset_required: ['Please confirm the reset.'],
              choices: ['Removing answer options with existing answers will delete them.']
            }
          ]
        })
      }
    ))

    renderManagement({ likertEnabled: true })
    fireEvent.click(await screen.findByText('Likert question'))
    fireEvent.click(screen.getByRole('button', { name: 'No answer' }))
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(
      await screen.findByText(
        'This question already has answers. Saving this change will delete existing answers.'
      )
    ).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Reset answers and save' }))

    expect(api.poll.change).toHaveBeenCalledTimes(2)
    const [payload] = api.poll.change.mock.calls[1]
    expect(payload.questions[0].reset_answers).toBe(true)
    expect(
      payload.questions[0].choices.some((choice) => choice.is_likert_no_answer)
    ).toBe(false)
  })

  it('asks for reset confirmation when the server rejects a save with responses', async () => {
    mockPollData = {
      ...mockPollData,
      questions: [
        { ...choiceQuestion, totalVoteCount: 0, totalAnswerCount: 0, hasResponses: false },
        openQuestion
      ]
    }
    api.poll.change.mockImplementationOnce(() => mockMakeDeferred(
      null,
      true,
      {
        status: 400,
        responseText: JSON.stringify({
          questions: [
            {
              reset_required: true,
              is_likert: [
                'Changing the question type will delete existing answers. Please confirm the reset.'
              ]
            }
          ]
        })
      }
    ))

    renderManagement({ likertEnabled: true })
    fireEvent.click(await screen.findByText('First question'))
    const likertTypeButton = screen
      .getAllByRole('button', { name: 'Likert scale' })
      .find((button) => button.classList.contains('poll-management__answer-type-btn'))
    fireEvent.click(likertTypeButton)

    // Local metadata says there are no responses, so no proactive warning.
    expect(
      screen.queryByText(
        'Changing the answer type may delete existing answers to this question.'
      )
    ).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(
      await screen.findByText(
        'This question already has answers. Saving this change will delete existing answers.'
      )
    ).toBeInTheDocument()
    expect(screen.getAllByText('First question').length).toBeGreaterThan(0)
    expect(document.querySelector('#alert')).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Reset answers and save' }))

    expect(api.poll.change).toHaveBeenCalledTimes(2)
    const [payload] = api.poll.change.mock.calls[1]
    expect(payload.questions[0].questionType).toBe('likert')
    expect(payload.questions[0].is_open).toBe(false)
    expect(payload.questions[0].multiple_choice).toBe(false)
    expect(payload.questions[0].reset_answers).toBe(true)
    expect(payload.questions[0].label).toBe('First question')
  })

  it('does not retry when the reset confirmation is cancelled', async () => {
    mockPollData = {
      ...mockPollData,
      questions: [{ ...choiceQuestion, hasResponses: false }, openQuestion]
    }
    api.poll.change.mockImplementationOnce(() => mockMakeDeferred(
      null,
      true,
      {
        status: 400,
        responseText: JSON.stringify({
          questions: [{ reset_required: true, is_likert: ['reset required'] }]
        })
      }
    ))

    renderManagement({ likertEnabled: true })
    fireEvent.click(await screen.findByText('First question'))
    const likertTypeButton = screen
      .getAllByRole('button', { name: 'Likert scale' })
      .find((button) => button.classList.contains('poll-management__answer-type-btn'))
    fireEvent.click(likertTypeButton)
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    await screen.findByText(
      'This question already has answers. Saving this change will delete existing answers.'
    )
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))

    expect(api.poll.change).toHaveBeenCalledTimes(1)
    expect(
      screen.queryByText(
        'This question already has answers. Saving this change will delete existing answers.'
      )
    ).not.toBeInTheDocument()
    expect(screen.queryAllByText(/^Item %\(number\)s/)).toHaveLength(0)
    expect(screen.getByRole('button', { name: 'Single choice' })).toHaveAttribute(
      'aria-pressed',
      'true'
    )
    expect(screen.getByRole('textbox', { name: /Answer #1/ })).toHaveValue('A')
    expect(screen.getByRole('textbox', { name: /Answer #2/ })).toHaveValue('B')
    expect(
      document.querySelector('.poll-management__list-item .poll-management__item')
    ).not.toHaveClass('poll-management__item--error')
    expect(
      screen.queryByText(
        'Changing the question type will delete existing answers. Please confirm the reset.'
      )
    ).not.toBeInTheDocument()
  })

  it('restores a removed no-answer option when a server reset confirmation is cancelled', async () => {
    const likertQuestion = {
      ...persistedLikertQuestion,
      totalVoteCount: 0,
      hasResponses: false,
      choices: [
        ...persistedLikertQuestion.choices,
        {
          id: 60,
          label: 'No answer',
          is_other_choice: false,
          is_likert_no_answer: true
        }
      ]
    }
    mockPollData = { ...mockPollData, questions: [likertQuestion] }
    mockSavedData = { ...mockSavedData, questions: [likertQuestion] }
    api.poll.change.mockImplementationOnce(() => mockMakeDeferred(
      null,
      true,
      {
        status: 400,
        responseText: JSON.stringify({
          questions: [
            {
              reset_required: ['Please confirm the reset.'],
              choices: ['Removing answer options with existing answers will delete them.']
            }
          ]
        })
      }
    ))

    renderManagement({ likertEnabled: true })
    fireEvent.click(await screen.findByText('Likert question'))
    const noAnswerButton = screen.getByRole('button', { name: 'No answer' })
    expect(noAnswerButton).toHaveAttribute('aria-pressed', 'true')

    fireEvent.click(noAnswerButton)
    expect(noAnswerButton).toHaveAttribute('aria-pressed', 'false')
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    await screen.findByText(
      'This question already has answers. Saving this change will delete existing answers.'
    )
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))

    expect(
      screen.queryByText(
        'This question already has answers. Saving this change will delete existing answers.'
      )
    ).not.toBeInTheDocument()
    expect(noAnswerButton).toHaveAttribute('aria-pressed', 'true')
    expect(
      document.querySelector('.poll-management__list-item .poll-management__item')
    ).not.toHaveClass('poll-management__item--error')

    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    const [payload] = api.poll.change.mock.calls[1]
    const noAnswer = payload.questions[0].choices.find(
      (choice) => choice.is_likert_no_answer
    )
    expect(noAnswer.id).toBe(60)
    expect(payload.questions[0].choices).toHaveLength(6)
  })

  it('preserves a confirmed reset across subsequent unsaved type changes', async () => {
    mockPollData = { ...mockPollData, questions: [persistedLikertQuestion] }
    mockSavedData = { ...mockSavedData, questions: [persistedLikertQuestion] }

    renderManagement({ likertEnabled: true })
    fireEvent.click(await screen.findByText('Likert question'))
    fireEvent.click(screen.getByRole('button', { name: 'Open Text' }))
    fireEvent.click(screen.getByRole('button', { name: 'Change answer type' }))
    fireEvent.click(screen.getByRole('button', { name: 'Single choice' }))
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    const [payload] = api.poll.change.mock.calls[0]
    expect(payload.questions[0].questionType).toBe('single')
    expect(payload.questions[0].reset_answers).toBe(true)
  })

  it('keeps a direct confirmed Likert-to-open change valid', async () => {
    mockPollData = { ...mockPollData, questions: [persistedLikertQuestion] }
    mockSavedData = { ...mockSavedData, questions: [persistedLikertQuestion] }

    renderManagement({ likertEnabled: true })
    fireEvent.click(await screen.findByText('Likert question'))
    fireEvent.click(screen.getByRole('button', { name: 'Open Text' }))
    fireEvent.click(screen.getByRole('button', { name: 'Change answer type' }))
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    const [payload] = api.poll.change.mock.calls[0]
    expect(payload.questions[0].questionType).toBe('open')
    expect(payload.questions[0].reset_answers).toBe(true)
  })

  it('clears a consumed reset after a stale successful save', async () => {
    mockPollData = {
      ...mockPollData,
      questions: [{ ...choiceQuestion, totalVoteCount: 2 }, openQuestion]
    }
    mockSavedData = { ...mockSavedData, questions: mockPollData.questions }
    mockChangePending = true

    renderManagement({ likertEnabled: true })
    fireEvent.click(await screen.findByText('First question'))
    const likertTypeButton = screen
      .getAllByRole('button', { name: 'Likert scale' })
      .find((button) => button.classList.contains('poll-management__answer-type-btn'))
    fireEvent.click(likertTypeButton)
    fireEvent.click(screen.getByRole('button', { name: 'Change answer type' }))
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    fireEvent.change(screen.getByRole('textbox', { name: /Question/ }), {
      target: { value: 'Edited while saving' }
    })

    await act(async () => {
      mockLastChangeDeferred.resolve(mockSavedData)
    })

    expect(document.querySelector('#alert')).toHaveTextContent(
      'Your previous changes were saved, but you have newer unsaved changes. Save again to apply them.'
    )
    expect(screen.queryByText('The poll has been updated.')).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    const [payload] = api.poll.change.mock.calls[1]
    expect(payload.questions[0].label).toBe('Edited while saving')
    expect(payload.questions[0].reset_answers).toBe(false)
  })

  it('merges saved choice IDs into newer edits after a stale save', async () => {
    const labels = [
      'Strongly disagree',
      'Disagree',
      'Neither agree nor disagree',
      'Agree',
      'Strongly agree'
    ]
    mockPollData = { ...mockPollData, questions: [choiceQuestion, openQuestion] }
    mockSavedData = {
      ...mockSavedData,
      questions: [
        {
          ...choiceQuestion,
          questionType: 'likert',
          is_likert: true,
          is_open: false,
          multiple_choice: false,
          choices: labels.map((label, index) => ({
            id: 70 + index,
            label,
            is_other_choice: false,
            is_likert_no_answer: false
          }))
        },
        openQuestion
      ]
    }
    mockChangePending = true

    renderManagement({ likertEnabled: true })
    fireEvent.click(await screen.findByText('First question'))
    const likertTypeButton = screen
      .getAllByRole('button', { name: 'Likert scale' })
      .find((button) => button.classList.contains('poll-management__answer-type-btn'))
    fireEvent.click(likertTypeButton)
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    fireEvent.change(screen.getByRole('textbox', { name: /Question/ }), {
      target: { value: 'Edited while saving' }
    })

    await act(async () => {
      mockLastChangeDeferred.resolve(mockSavedData)
    })

    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    const [payload] = api.poll.change.mock.calls[1]
    expect(payload.questions[0].label).toBe('Edited while saving')
    expect(payload.questions[0].reset_answers).toBe(false)
    expect(payload.questions[0].choices.map((choice) => choice.id)).toEqual([
      70, 71, 72, 73, 74
    ])
  })

  it('clears the no-answer ID restored before a stale save completes', async () => {
    const noAnswerChoice = {
      id: 60,
      label: 'No answer',
      is_other_choice: false,
      is_likert_no_answer: true
    }
    const likertQuestion = {
      ...persistedLikertQuestion,
      choices: [...persistedLikertQuestion.choices, noAnswerChoice]
    }
    const savedQuestion = {
      ...persistedLikertQuestion,
      choices: persistedLikertQuestion.choices
    }
    mockPollData = { ...mockPollData, questions: [likertQuestion] }
    mockSavedData = { ...mockSavedData, questions: [savedQuestion] }
    mockChangePending = true

    renderManagement({ likertEnabled: true })
    fireEvent.click(await screen.findByText('Likert question'))
    fireEvent.click(screen.getByRole('button', { name: 'No answer' }))
    fireEvent.click(screen.getByRole('button', { name: 'Remove answer option' }))
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    fireEvent.click(screen.getByRole('button', { name: 'No answer' }))

    await act(async () => {
      mockLastChangeDeferred.resolve(mockSavedData)
    })

    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    const [payload] = api.poll.change.mock.calls[1]
    const noAnswer = payload.questions[0].choices.find(
      (choice) => choice.is_likert_no_answer
    )
    expect(noAnswer.id).toBeUndefined()
    expect(
      payload.questions[0].choices
        .filter((choice) => !choice.is_likert_no_answer)
        .map((choice) => choice.id)
    ).toEqual([50, 51, 52, 53, 54])
  })

  it('does not restore a stale no-answer ID after a stale save removed it', async () => {
    const noAnswerChoice = {
      id: 60,
      label: 'No answer',
      is_other_choice: false,
      is_likert_no_answer: true
    }
    const likertQuestion = {
      ...persistedLikertQuestion,
      choices: [...persistedLikertQuestion.choices, noAnswerChoice]
    }
    const savedQuestion = {
      ...persistedLikertQuestion,
      choices: persistedLikertQuestion.choices
    }
    mockPollData = { ...mockPollData, questions: [likertQuestion] }
    mockSavedData = { ...mockSavedData, questions: [savedQuestion] }
    mockChangePending = true

    renderManagement({ likertEnabled: true })
    fireEvent.click(await screen.findByText('Likert question'))
    fireEvent.click(screen.getByRole('button', { name: 'No answer' }))
    fireEvent.click(screen.getByRole('button', { name: 'Remove answer option' }))
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    fireEvent.change(screen.getByRole('textbox', { name: /Question/ }), {
      target: { value: 'Edited while saving' }
    })

    await act(async () => {
      mockLastChangeDeferred.resolve(mockSavedData)
    })

    fireEvent.click(screen.getByRole('button', { name: 'No answer' }))
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    const [payload] = api.poll.change.mock.calls[1]
    const noAnswer = payload.questions[0].choices.find(
      (choice) => choice.is_likert_no_answer
    )
    expect(payload.questions[0].label).toBe('Edited while saving')
    expect(noAnswer.id).toBeUndefined()
  })

  it('does not show a reset prompt for a question deleted while saving', async () => {
    mockPollData = {
      ...mockPollData,
      questions: [{ ...choiceQuestion, totalVoteCount: 2 }, openQuestion]
    }
    mockChangePending = true

    renderManagement({ likertEnabled: true })
    fireEvent.click(await screen.findByText('First question'))
    const likertTypeButton = screen
      .getAllByRole('button', { name: 'Likert scale' })
      .find((button) => button.classList.contains('poll-management__answer-type-btn'))
    fireEvent.click(likertTypeButton)
    fireEvent.click(screen.getByRole('button', { name: 'Change answer type' }))
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    fireEvent.click(screen.getAllByLabelText('Delete question')[0])
    fireEvent.click(screen.getByLabelText('Confirm delete'))

    await act(async () => {
      mockLastChangeDeferred.reject({
        status: 400,
        responseText: JSON.stringify({
          questions: [
            {
              reset_required: ['Please confirm the reset.'],
              is_likert: ['Changing the question type will delete existing answers.']
            }
          ]
        })
      })
    })

    expect(
      screen.queryByText(
        'This question already has answers. Saving this change will delete existing answers.'
      )
    ).not.toBeInTheDocument()
    expect(document.querySelector('#alert')).toHaveTextContent(
      'The poll could not be updated. Please check the data you entered again.'
    )
  })

  it('preserves a reset authorization created while a label save is pending', async () => {
    mockPollData = {
      ...mockPollData,
      questions: [{ ...choiceQuestion, totalVoteCount: 2 }, openQuestion]
    }
    mockChangePending = true

    renderManagement({ likertEnabled: true })
    fireEvent.click(await screen.findByText('First question'))
    fireEvent.change(screen.getByRole('textbox', { name: /Question/ }), {
      target: { value: 'Label edit' }
    })
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    const likertTypeButton = screen
      .getAllByRole('button', { name: 'Likert scale' })
      .find((button) => button.classList.contains('poll-management__answer-type-btn'))
    fireEvent.click(likertTypeButton)
    fireEvent.click(screen.getByRole('button', { name: 'Change answer type' }))

    await act(async () => {
      mockLastChangeDeferred.resolve(mockSavedData)
    })

    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    const [payload] = api.poll.change.mock.calls[1]
    expect(payload.questions[0].label).toBe('Label edit')
    expect(payload.questions[0].reset_answers).toBe(true)
  })
})
