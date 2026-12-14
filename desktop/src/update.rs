//! Update notice: tells the user when a newer hivetime release is out (Q172).

#[cfg(test)]
mod tests {
    use std::io::{Read, Write};
    use std::net::TcpListener;
    use std::thread;

    use super::*;

    /// The start of a `git-upload-pack` ref advertisement as GitHub sends it.
    const REFS: &str = "001e# service=git-upload-pack\n0000\
        0155a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2 HEAD\0multi_ack thin-pack side-band\n\
        003fa1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2 refs/heads/dev\n\
        0041a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2 refs/tags/v0.1.0\n\
        0044a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2 refs/tags/v0.1.0^{}\n\
        0041a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2 refs/tags/v0.2.0\n\
        0045a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2 refs/tags/v0.3.0-rc1\n\
        0000";

    fn tags(names: &[&str]) -> Vec<String> {
        names.iter().map(|name| name.to_string()).collect()
    }

    #[test]
    fn a_release_tag_reads_as_a_version() {
        assert_eq!(parse("v0.2.0"), Some((0, 2, 0)));
        assert_eq!(parse("1.10.3"), Some((1, 10, 3)));
    }

    #[test]
    fn anything_but_a_plain_release_is_no_version() {
        for name in ["v0.2", "v0.3.0-rc1", "latest", "v1.2.3.4", "vx.1.2", ""] {
            assert_eq!(parse(name), None, "{name}");
        }
    }

    #[test]
    fn the_newest_release_above_the_running_one_is_offered() {
        let all = tags(&["v0.1.0", "v0.2.0", "v0.10.0", "junk"]);
        assert_eq!(newer("0.1.0", &all), Some("0.10.0".into()));
    }

    #[test]
    fn nothing_is_offered_when_the_app_is_newest_or_ahead() {
        let all = tags(&["v0.1.0", "v0.2.0"]);
        assert_eq!(newer("0.2.0", &all), None);
        assert_eq!(newer("0.3.0", &all), None);
        assert_eq!(newer("0.2.0", &[]), None);
    }

    #[test]
    fn tags_come_out_of_the_ref_advertisement_once_each() {
        assert_eq!(tags_in(REFS), tags(&["v0.1.0", "v0.2.0", "v0.3.0-rc1"]));
    }

    #[test]
    fn the_update_command_matches_the_installer_of_this_system() {
        if cfg!(windows) {
            assert_eq!(command(), r".\hivetime.ps1 update");
        } else {
            assert_eq!(command(), "./hivetime.sh update");
        }
    }

    #[test]
    fn the_notice_names_the_version_and_the_command() {
        let text = notice("0.2.0");
        assert!(text.contains("hivetime 0.2.0"), "{text}");
        assert!(text.contains(command()), "{text}");
    }

    #[test]
    fn fetch_reads_the_tags_from_the_repo_over_http() {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let base = format!("http://{}", listener.local_addr().unwrap());
        let server = thread::spawn(move || {
            let (mut stream, _) = listener.accept().unwrap();
            let mut request = [0u8; 4096];
            let read = stream.read(&mut request).unwrap();
            let body = REFS.as_bytes();
            let head = format!(
                "HTTP/1.1 200 OK\r\nContent-Type: application/x-git-upload-pack-advertisement\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
                body.len()
            );
            stream.write_all(head.as_bytes()).unwrap();
            stream.write_all(body).unwrap();
            String::from_utf8_lossy(&request[..read]).into_owned()
        });
        assert_eq!(
            fetch_tags(&base).unwrap(),
            tags(&["v0.1.0", "v0.2.0", "v0.3.0-rc1"])
        );
        let request = server.join().unwrap();
        assert!(
            request.starts_with("GET /info/refs?service=git-upload-pack "),
            "{request}"
        );
    }

    #[test]
    fn a_dead_repo_url_is_an_error_not_a_panic() {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let base = format!("http://{}", listener.local_addr().unwrap());
        drop(listener);
        assert!(fetch_tags(&base).is_err());
    }
}
