<?php
/**
 * Plugin Name: FUWA3E Rank Math REST Bridge (Experimental)
 * Description: Private, capability-checked REST access to existing Rank Math post meta.
 * Version: 0.1.0
 *
 * This file is a design/test artifact only. It is not installed or activated.
 * It does not register public post meta and does not modify Rank Math.
 */

if ( ! defined( 'ABSPATH' ) ) {
    exit;
}

const FUWA3E_RANK_MATH_META_KEYS = array(
    'rank_math_focus_keyword',
    'rank_math_title',
    'rank_math_description',
);

function fuwa3e_rank_math_bridge_allowed_post( $post_id ) {
    $post = get_post( $post_id );
    if ( ! $post || ! in_array( $post->post_type, array( 'post', 'product' ), true ) ) {
        return false;
    }

    return current_user_can( 'edit_post', $post_id );
}

function fuwa3e_rank_math_bridge_sanitize( $key, $value ) {
    if ( ! is_string( $value ) ) {
        return new WP_Error( 'invalid_value', 'Metadata values must be strings.', array( 'status' => 400 ) );
    }

    if ( 'rank_math_focus_keyword' === $key ) {
        $parts = preg_split( '/[,;\r\n|]+/', $value );
        $parts = array_filter( array_map( 'sanitize_text_field', $parts ) );
        $value = implode( ', ', array_unique( $parts ) );
        $max_length = 1000;
    } elseif ( 'rank_math_title' === $key ) {
        $value = sanitize_text_field( $value );
        $max_length = 255;
    } else {
        $value = sanitize_textarea_field( $value );
        $max_length = 320;
    }

    if ( '' === $value || strlen( $value ) > $max_length ) {
        return new WP_Error( 'invalid_value', 'Metadata value is empty or exceeds its length limit.', array( 'status' => 400 ) );
    }

    return $value;
}

function fuwa3e_rank_math_bridge_read( WP_REST_Request $request ) {
    $post_id = absint( $request['id'] );
    $result  = array(
        'post_id' => $post_id,
        'post_type' => get_post_type( $post_id ),
        'meta' => array(),
    );

    foreach ( FUWA3E_RANK_MATH_META_KEYS as $key ) {
        $exists = metadata_exists( 'post', $post_id, $key );
        $value  = get_post_meta( $post_id, $key, true );
        $result['meta'][ $key ] = array(
            'state' => ( $exists && '' !== $value ) ? 'set' : 'not_set',
        );
        if ( $exists && '' !== $value ) {
            $result['meta'][ $key ]['value'] = $value;
        }
    }

    return rest_ensure_response( $result );
}

function fuwa3e_rank_math_bridge_update( WP_REST_Request $request ) {
    $post_id = absint( $request['id'] );
    $params  = $request->get_json_params();
    $updates = isset( $params['meta'] ) && is_array( $params['meta'] ) ? $params['meta'] : array();

    if ( empty( $updates ) ) {
        return new WP_Error( 'missing_meta', 'Provide a non-empty meta object.', array( 'status' => 400 ) );
    }

    foreach ( $updates as $key => $value ) {
        if ( ! in_array( $key, FUWA3E_RANK_MATH_META_KEYS, true ) ) {
            return new WP_Error( 'unsupported_meta', 'The metadata key is not allowlisted.', array( 'status' => 400 ) );
        }

        $clean = fuwa3e_rank_math_bridge_sanitize( $key, $value );
        if ( is_wp_error( $clean ) ) {
            return $clean;
        }
        update_post_meta( $post_id, $key, $clean );
    }

    return fuwa3e_rank_math_bridge_read( $request );
}

add_action(
    'rest_api_init',
    function () {
        register_rest_route(
            'fuwa3e/v1',
            '/seo-meta/(?P<id>\d+)',
            array(
                array(
                    'methods'             => WP_REST_Server::READABLE,
                    'callback'            => 'fuwa3e_rank_math_bridge_read',
                    'permission_callback' => function ( WP_REST_Request $request ) {
                        return fuwa3e_rank_math_bridge_allowed_post( absint( $request['id'] ) );
                    },
                ),
                array(
                    'methods'             => WP_REST_Server::CREATABLE,
                    'callback'            => 'fuwa3e_rank_math_bridge_update',
                    'permission_callback' => function ( WP_REST_Request $request ) {
                        return fuwa3e_rank_math_bridge_allowed_post( absint( $request['id'] ) );
                    },
                ),
            )
        );
    }
);
