		std::shared_ptr<Filesystem::ProcessState> _developmentFilesystem;
		uint64_t _lastFilesystemAttachment = 0;
		int _filesystemAdmissionStatusLocked() const;
		bool _filesystemThreadMatchesLocked(const std::shared_ptr<Thread>& thread, uint64_t identity) const;
		int _selectDevelopmentFilesystem(const std::shared_ptr<Thread>& thread,
			const Filesystem::DevelopmentHandle* handle, Filesystem::ProcessOperation& output);
		int _filesystemPublicationStatusLocked(const Filesystem::ProcessOperation& operation) const;
		int _reserveDevelopmentHandle(const Filesystem::ProcessOperation& operation, size_t& slot, uint64_t& serial);
		int _completeDevelopmentHandle(const Filesystem::ProcessOperation& operation, size_t slot, uint64_t serial,
			Filesystem::RecordedReference object, bool closeOnExec, int status, Filesystem::DevelopmentHandle& output);
		int attachDevelopmentFilesystem(Filesystem::PathContext context, uint16_t mask,
			size_t handleLimit = 256, size_t threadDirectoryLimit = 64);
		int detachDevelopmentFilesystem();
		int developmentFilesystemUmask(const std::shared_ptr<Thread>& thread, uint16_t mask, uint16_t& previous);
		int developmentFilesystemChdir(const std::shared_ptr<Thread>& thread, const std::string& path,
			bool threadOnly = false, const Filesystem::DevelopmentHandle* directory = nullptr);
		int developmentFilesystemClearThreadDirectory(const std::shared_ptr<Thread>& thread);
		int developmentFilesystemOpen(const std::shared_ptr<Thread>& thread, const std::string& path,
			Filesystem::DataAccess access, bool closeOnExec, Filesystem::DevelopmentHandle& output,
			const Filesystem::DevelopmentHandle* directory = nullptr);
		int developmentFilesystemOpenDirectory(const std::shared_ptr<Thread>& thread, const std::string& path,
			bool closeOnExec, Filesystem::DevelopmentHandle& output, const Filesystem::DevelopmentHandle* directory = nullptr);
		int developmentFilesystemCreate(const std::shared_ptr<Thread>& thread, const std::string& path,
			uint16_t mode, Filesystem::DataAccess access, bool closeOnExec, Filesystem::DevelopmentHandle& output,
			const Filesystem::DevelopmentHandle* directory = nullptr);
		int developmentFilesystemRead(const std::shared_ptr<Thread>& thread, const Filesystem::DevelopmentHandle& handle,
			uint64_t offset, size_t size, std::vector<uint8_t>& output);
		int developmentFilesystemWrite(const std::shared_ptr<Thread>& thread, const Filesystem::DevelopmentHandle& handle,
			uint64_t offset, const std::vector<uint8_t>& bytes);
		int developmentFilesystemStatus(const std::shared_ptr<Thread>& thread, const Filesystem::DevelopmentHandle& handle,
			Filesystem::RecordedStatus& output);
		// Like the descriptor flag rule of dup, the new entry starts without
		// CLOEXEC. The retained grant is shared; no sequential offset is offered.
		int developmentFilesystemDuplicate(const std::shared_ptr<Thread>& thread,
			const Filesystem::DevelopmentHandle& handle, Filesystem::DevelopmentHandle& output);
		int developmentFilesystemClose(const std::shared_ptr<Thread>& thread, const Filesystem::DevelopmentHandle& handle);
