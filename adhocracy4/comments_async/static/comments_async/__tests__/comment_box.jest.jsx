import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import CommentBox from '../comment_box'
import api from '../../../../static/api'

jest.mock('../../../../static/api')

afterEach(() => {
  jest.clearAllMocks()
})

describe('CommentBox Component', () => {
  const defaultProps = {
    anchoredCommentId: null,
    id: 0,
    noControlBar: false,
    subjectId: 0,
    subjectType: 108,
    useModeratorMarked: null,
    withCategories: false
  }

  const comment = {
    ai_report: null,
    author_is_moderator: false,
    child_comments: [],
    comment: 'This is a test comment.',
    comment_categories: null,
    comment_content_type: 108,
    content_type: 107,
    created: 'May 21, 2024, 11:44 a.m.',
    displayNotification: false,
    editError: null,
    errorMessage: null,
    id: 1,
    is_blocked: false,
    is_censored: false,
    is_deleted: false,
    is_moderator_marked: false,
    is_removed: false,
    moderator_feedback: null,
    modified: null,
    object_pk: 0,
    ratings: {
      positive_ratings: 0,
      negative_ratings: 0,
      current_user_rating_value: null,
      current_user_rating_id: null
    },
    replyError: null,
    user_image: null,
    user_image_fallback: null,
    user_info: {
      is_users_own_comment: false,
      authenticated_user_pk: 0,
      has_viewing_permission: true,
      has_rating_permission: true,
      has_changing_permission: false,
      has_deleting_permission: false,
      has_moderating_permission: false,
      has_comment_commenting_permission: true
    },
    user_name: 'Participant 1',
    user_pk: 1,
    user_profile_url: ''
  }

  test('renders CommentBox', () => {
    api.comments.setComments({
      results: []
    })
    render(<CommentBox {...defaultProps} />)
  })

  test('comments are fetched and loading spinners is hidden', () => {
    api.comments.setComments({ results: [] })
    const tree = render(<CommentBox {...defaultProps} />)
    expect(tree).toMatchSnapshot()

    expect(api.comments.get).toHaveBeenCalledTimes(1)
    const loading = screen.getByText(/Loading.../)
    expect(loading.closest('div')).toHaveClass('d-none')
  })

  test('hides the placeholder when disabled', () => {
    api.comments.setComments({
      results: [],
      has_commenting_permission: true,
      project_is_public: true,
      use_org_terms_of_use: false,
      user_has_agreed: true
    })
    render(<CommentBox {...defaultProps} showPlaceholder={false} />)
    expect(screen.getByLabelText(/Your comment/)).not.toHaveAttribute(
      'placeholder'
    )
  })

  test('renders the legacy layout when compact layout is disabled', () => {
    api.comments.setComments({
      results: [],
      has_commenting_permission: true,
      project_is_public: true,
      use_org_terms_of_use: false,
      user_has_agreed: true
    })
    render(<CommentBox {...defaultProps} compactLayout={false} />)
    expect(screen.getByText('Join the discussion')).toBeInTheDocument()
    expect(screen.getByLabelText(/Your comment/)).not.toHaveAttribute(
      'placeholder'
    )
  })

  test('renders loaded comments with the legacy component when compact layout is disabled', () => {
    api.comments.setComments({
      results: [comment],
      has_commenting_permission: true,
      project_is_public: true,
      use_org_terms_of_use: false,
      user_has_agreed: true
    })
    const { container } = render(<CommentBox {...defaultProps} compactLayout={false} />)

    expect(screen.getByText('This is a test comment.')).toBeInTheDocument()
    expect(container.querySelector('.a4-comments__box .row')).toBeInTheDocument()
    expect(container.querySelector('.a4-comments__content')).not.toBeInTheDocument()
  })

  test('more comments are fetched on scroll', async () => {
    global.fetch = jest.fn().mockResolvedValue({
      json: () => {
        return { results: [] }
      }
    })
    api.comments.setComments({
      results: [],
      next: 'https://liqd.net/next_comments'
    })
    render(<CommentBox {...defaultProps} />)
    expect(api.comments.get).toHaveBeenCalledTimes(1)
    const loading = screen.getByText(/Loading.../)
    expect(loading.closest('div')).toHaveClass('d-none')
    fireEvent.scroll(window, { y: 500 })
    await waitFor(() => {
      expect(fetch).toHaveBeenCalledTimes(1)
      expect(fetch).toHaveBeenCalledWith('https://liqd.net/next_comments')
    })
  })
})
