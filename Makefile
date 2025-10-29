clean:
	rm -rf db manager_data processor_data downloads
	rm -rf __pycache__
run-registry:
	mkdir -p ./db/registry
	icegridregistry --Ice.Config=Registry.config &
run-icebox:
	icebox --Ice.Config=IceBox.config &
run-vpfactory:
	./VPFactory.py --Ice.Config=app.config

run-manager:
	./ProcessingManager.py --Ice.Config=app.config

run-client:
	./Client.py --Ice.Config=app.config \
	"PManager -t -e 1.1 @ PManagerAdapter" \
	video/example2_1920_1080_60fps.mp4 \
	4
