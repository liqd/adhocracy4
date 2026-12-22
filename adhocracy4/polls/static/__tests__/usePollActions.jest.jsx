import { renderHook, act } from '@testing-library/react'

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

jest.mock('../PollDetail/hooks/usePollSubmission', () => ({
  usePollSubmission: () => ({ submitVotes: jest.fn() })
}))

import { usePollActions } from '../PollDetail/hooks/usePollActions'
import { ACTIONS, STATES } from '../PollDetail/utils/stateMachine'
import { MANDATORY_QUESTION_ERROR } from '../PollDetail/utils/alerts'

const mandatoryChoice = {
  id: 1,
  label: 'Pick one',
  is_open: false,
  is_mandatory: true,
  multiple_choice: false,
  choices: [{ id: 10, label: 'A', is_other_choice: false }]
}

const mandatoryOpen = {
  id: 2,
  label: 'Say something',
  is_open: true,
  is_mandatory: true,
  multiple_choice: false,
  choices: []
}

const baseState = {
  state: STATES.ANSWERING,
  questions: [mandatoryChoice, mandatoryOpen],
  currentQuestionIndex: 0,
  userAnswers: {},
  canVote: true,
  captchaEnabled: false,
  allowUnregisteredUsers: false,
  isAuthenticated: true,
  useTermsOfUse: false,
  agreedTermsOfUse: false,
  checkedTermsOfUse: false,
  captcha: ''
}

const renderActions = (state = baseState) => {
  const dispatch = jest.fn()
  const { result } = renderHook(() => usePollActions(state, dispatch, 1))
  return { result, dispatch }
}

describe('usePollActions mandatory question validation', () => {
  it('blocks Next for an unanswered mandatory question and sets its error', () => {
    const { result, dispatch } = renderActions()

    act(() => result.current.handleNext())

    expect(dispatch).toHaveBeenCalledWith({
      type: ACTIONS.SET_QUESTION_ERRORS,
      payload: { 1: [MANDATORY_QUESTION_ERROR] }
    })
    expect(dispatch).not.toHaveBeenCalledWith({ type: ACTIONS.NEXT_QUESTION })
  })

  it('moves on once the mandatory question is answered', () => {
    const { result, dispatch } = renderActions({
      ...baseState,
      userAnswers: { 1: { choices: [10], open_answer: '', other_choice_answer: '' } }
    })

    act(() => result.current.handleNext())

    expect(dispatch).toHaveBeenCalledWith({ type: ACTIONS.NEXT_QUESTION })
  })

  it('sets errors for all unanswered mandatory questions on submit', async () => {
    const { result, dispatch } = renderActions()

    await act(async () => {
      await result.current.handleSubmitAll()
    })

    expect(dispatch).toHaveBeenCalledWith({
      type: ACTIONS.SET_QUESTION_ERRORS,
      payload: {
        1: [MANDATORY_QUESTION_ERROR],
        2: [MANDATORY_QUESTION_ERROR]
      }
    })
    expect(dispatch).toHaveBeenCalledWith({
      type: ACTIONS.GO_TO_QUESTION,
      payload: 0
    })
    expect(dispatch).not.toHaveBeenCalledWith({ type: ACTIONS.SUBMIT_START })
  })

  it('jumps to the first unanswered mandatory question on submit', async () => {
    const { result, dispatch } = renderActions({
      ...baseState,
      userAnswers: { 1: { choices: [10], open_answer: '', other_choice_answer: '' } }
    })

    await act(async () => {
      await result.current.handleSubmitAll()
    })

    expect(dispatch).toHaveBeenCalledWith({
      type: ACTIONS.SET_QUESTION_ERRORS,
      payload: { 2: [MANDATORY_QUESTION_ERROR] }
    })
    expect(dispatch).toHaveBeenCalledWith({
      type: ACTIONS.GO_TO_QUESTION,
      payload: 1
    })
  })
})
