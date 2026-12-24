<?php
/**
 * Plugin Name: FUWA3E Agent 1 Rank Math Focus Keyword Bridge
 * Description: Authenticated, Draft-only REST access to Agent 1 Post identity and Rank Math Focus Keyword.
 * Version: 0.2.0
 */

if ( ! defined( 'ABSPATH' ) ) {
    exit;
}

const FUWA3E_AGENT1_RANK_MATH_FOCUS_KEY = 'rank_math_focus_keyword';
const FUWA3E_AGENT1_POST_CODE_META_KEY   = '_fuwa3e_agent1_post_code';

function fuwa3e_agent1_valid_post_code( $value ) {
    return is_string( $value ) && (bool) preg_match( '/^POST-[0-9]{3,}$/', $value );
}

function fuwa3e_agent1_sanitize_post_code( $value ) {
    $value = is_string( $value ) ? sanitize_text_field( $value ) : '';
    return fuwa3e_agent1_valid_post_code( $value ) ? $value : '';
}

add_action(
    'init',
    function () {
        register_post_meta(
            'post',
            FUWA3E_AGENT1_POST_CODE_META_KEY,
            array(
                'type'              => 'string',
                'single'            => true,
                'show_in_rest'      => true,
                'sanitize_callback' => 'fuwa3e_agent1_sanitize_post_code',
                'auth_callback'     => function ( $allowed, $meta_key, $post_id ) {
                    return 'post' === get_post_type( (int) $post_id )
                        && current_user_can( 'edit_post', (int) $post_id );
                },
            )
        );
    }
);

function fuwa3e_agent1_rank_math_allowed_draft( $post_id ) {
    $post = get_post( $post_id );

    return $post
        && 'post' === $post->post_type
        && 'draft' === $post->post_status
        && current_user_can( 'edit_post', $post_id );
}

function fuwa3e_agent1_rank_math_read( WP_REST_Request $request ) {
    $post_id = absint( $request['id'] );
    if ( ! fuwa3e_agent1_rank_math_allowed_draft( $post_id ) ) {
        return new WP_Error( 'forbidden_post', 'Only an editable Draft Post is allowed.', array( 'status' => 403 ) );
    }

    $bound_code = get_post_meta( $post_id, FUWA3E_AGENT1_POST_CODE_META_KEY, true );
    $exists     = metadata_exists( 'post', $post_id, FUWA3E_AGENT1_RANK_MATH_FOCUS_KEY );
    $value      = get_post_meta( $post_id, FUWA3E_AGENT1_RANK_MATH_FOCUS_KEY, true );

    return rest_ensure_response(
        array(
            'post_id'       => $post_id,
            'post_type'     => 'post',
            'status'        => get_post_status( $post_id ),
            'post_code'     => fuwa3e_agent1_valid_post_code( $bound_code ) ? $bound_code : null,
            'binding_state' => fuwa3e_agent1_valid_post_code( $bound_code ) ? 'bound' : 'not_bound',
            'meta'          => array(
                FUWA3E_AGENT1_RANK_MATH_FOCUS_KEY => array(
                    'state' => ( $exists && '' !== $value ) ? 'set' : 'not_set',
                    'value' => ( $exists && '' !== $value ) ? $value : null,
                ),
            ),
        )
    );
}

function fuwa3e_agent1_rank_math_update( WP_REST_Request $request ) {
    $post_id = absint( $request['id'] );
    if ( ! fuwa3e_agent1_rank_math_allowed_draft( $post_id ) ) {
        return new WP_Error( 'forbidden_post', 'Only an editable Draft Post is allowed.', array( 'status' => 403 ) );
    }

    $params         = $request->get_json_params();
    $post_code      = isset( $params['post_code'] ) && is_string( $params['post_code'] )
        ? sanitize_text_field( $params['post_code'] )
        : '';
    $expected_slug  = isset( $params['expected_slug'] ) && is_string( $params['expected_slug'] )
        ? sanitize_title( $params['expected_slug'] )
        : '';
    $expected_title = isset( $params['expected_title'] ) && is_string( $params['expected_title'] )
        ? sanitize_text_field( $params['expected_title'] )
        : '';
    $updates        = isset( $params['meta'] ) && is_array( $params['meta'] ) ? $params['meta'] : array();

    if ( ! fuwa3e_agent1_valid_post_code( $post_code ) ) {
        return new WP_Error( 'invalid_post_code', 'A valid Agent 1 post code is required.', array( 'status' => 400 ) );
    }

    $bound_code = get_post_meta( $post_id, FUWA3E_AGENT1_POST_CODE_META_KEY, true );
    if ( ! fuwa3e_agent1_valid_post_code( $bound_code ) || ! hash_equals( $bound_code, $post_code ) ) {
        return new WP_Error( 'post_code_binding_mismatch', 'Post code is not bound to this Draft Post.', array( 'status' => 409 ) );
    }
    if ( '' === $expected_slug || '' === $expected_title ) {
        return new WP_Error( 'missing_identity', 'Expected Draft slug and title are required.', array( 'status' => 400 ) );
    }
    if ( get_post_field( 'post_name', $post_id ) !== $expected_slug ) {
        return new WP_Error( 'post_identity_mismatch', 'Draft slug does not match the Publisher handoff.', array( 'status' => 409 ) );
    }
    if ( get_post_field( 'post_title', $post_id ) !== $expected_title ) {
        return new WP_Error( 'post_identity_mismatch', 'Draft title does not match the Publisher handoff.', array( 'status' => 409 ) );
    }
    if ( ! is_array( $updates ) || array_keys( $updates ) !== array( FUWA3E_AGENT1_RANK_MATH_FOCUS_KEY ) ) {
        return new WP_Error( 'unsupported_meta', 'Only rank_math_focus_keyword may be updated.', array( 'status' => 400 ) );
    }
    if ( ! is_string( $updates[ FUWA3E_AGENT1_RANK_MATH_FOCUS_KEY ] ) ) {
        return new WP_Error( 'invalid_value', 'Focus Keyword must be a string.', array( 'status' => 400 ) );
    }

    $focus_keyword = sanitize_text_field( $updates[ FUWA3E_AGENT1_RANK_MATH_FOCUS_KEY ] );
    if ( '' === $focus_keyword || strlen( $focus_keyword ) > 1000 ) {
        return new WP_Error( 'invalid_value', 'Focus Keyword is empty or exceeds its length limit.', array( 'status' => 400 ) );
    }

    update_post_meta( $post_id, FUWA3E_AGENT1_RANK_MATH_FOCUS_KEY, $focus_keyword );
    $response = fuwa3e_agent1_rank_math_read( $request );
    if ( is_wp_error( $response ) ) {
        return $response;
    }
    $data = $response->get_data();
    if ( $data['post_code'] !== $post_code || $data['meta'][ FUWA3E_AGENT1_RANK_MATH_FOCUS_KEY ]['value'] !== $focus_keyword ) {
        return new WP_Error( 'readback_mismatch', 'Rank Math Focus Keyword readback did not match the requested value.', array( 'status' => 500 ) );
    }

    return rest_ensure_response( $data );
}

add_action(
    'rest_api_init',
    function () {
        register_rest_route(
            'fuwa3e-agent1/v1',
            '/seo-meta/(?P<id>\d+)',
            array(
                array(
                    'methods'             => WP_REST_Server::READABLE,
                    'callback'            => 'fuwa3e_agent1_rank_math_read',
                    'permission_callback' => function ( WP_REST_Request $request ) {
                        return fuwa3e_agent1_rank_math_allowed_draft( absint( $request['id'] ) );
                    },
                ),
                array(
                    'methods'             => WP_REST_Server::CREATABLE,
                    'callback'            => 'fuwa3e_agent1_rank_math_update',
                    'permission_callback' => function ( WP_REST_Request $request ) {
                        return fuwa3e_agent1_rank_math_allowed_draft( absint( $request['id'] ) );
                    },
                ),
            )
        );
    }
);
