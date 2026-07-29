package com.personalai.platform.shared.exception;

public class ResourceNotFoundException extends AppException {
    public ResourceNotFoundException(String resource, String id) {
        super(resource + " not found: " + id, 404);
    }
}